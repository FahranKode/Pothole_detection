import cv2 as cv
import numpy as np
import supervision as sv
import onnxruntime as ort
from track.byte_tracker import ByteTrackTracker
import time
import ctypes

"""
Karena dalam proyek kita tidak langsung menggunakan ultralytics library karna lumayan besar untuk di
install. Oleh sebab itu, kita menggunakan kode inference manual menggunakan tensorrt dan ctypes untuk alokasi
memori gpu dan inference model.

Karena dalam kode ini tidak menggunakan pycuda, Maka sebagai gantinya akan menggunakan ctypes untuk membaca
file share libcudart.so. File tersebut berisi fungsi runtime cuda pada perangkat jetson.


"""

#gpu memory
cudart = ctypes.CDLL("libcudart.so")

"""
Dalama nvidia jetson, Kita akan menggunakan angka 1 dan 2 sebagai nilai pada variable H2D dan D2H
Nilai ini dipilih karena merupakan standar yang digunakan oleh pihak developer. Nilai tersebut  
merepresentasikan cpu(1) dan gpu(2)

"""
H2D, D2H = 1, 2

"""

Untuk melakukan prediksi (inference) pada model machine learning. Diperlukan alokasi memori dan flow tensor
dari cpu ke gpu. Oleh sebab itu kode dibawah digunakna untuk membuat pipeline yang nantinya dapat digunakan
untuk mengalokasikan data berupa tensor 3D (C,H,W) ke dalam gpu sehingga dapat diproses oleh model.

Kode dibawah merupakan kode yang akan digunakan untuk mendeklarasikan kebutuhan pipeline mengggunakan 
argtypes = argumentype dan restype = return type

"""

# menunjuk memori pada gpu dan menyiapkan besar memori yang dinginkan
cudart.cudaMalloc.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t] 
cudart.cudaMalloc.restype = ctypes.c_int
#membebaskan memori yang sudah tidak terpakai 
cudart.cudaFree.argtypes = [ctypes.c_void_p]
cudart.cudaFree.restype = ctypes.c_int
#membuat tempat untuk antrean data dengan nilai keluaran int sebagai indikator berhasil
cudart.cudaStreamCreate.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
cudart.cudaStreamCreate.restype = ctypes.c_int
#data pipeline yang sudah tidak digunakan akan dihancurkan(hilanh)
cudart.cudaStreamDestroy.argtypes = [ctypes.c_void_p]
cudart.cudaStreamDestroy.restype = ctypes.c_int

cudart.cudaStreamSynchronize.argtypes = [ctypes.c_void_p]
cudart.cudaStreamSynchronize.restype = ctypes.c_int

cudart.cudaMemcpyAsync.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_void_p]
cudart.cudaMemcpyAsync.restype = ctypes.c_int

class trtinference:
    def __init__(self, engine_path):
        
        logger = trt.Logger(trt.Logger.WARNING)
        with open(engine_path, "rb") as f:
            self.engine = trt.Runtime(logger).deserialize_cuda_engine(f.read())
        self.context = self.engine.create_execution_context()

        self.stream = ctypes.c_void_p()
        cudart.cudaStreamCreate(ctypes.byref(self.stream))

        self.bindings = []
        self.input_info = None
        self.output_info = []

        for i in range(self.engine.num_bindings):

            dtype = trt.nptype(self.engine.get_binding_dtype(i))
            shape = tuple(self.context.get_binding_shape(i))
            host_buf = np.empty(int(np.prod(shape)), dtype=dtype)

            dev_ptr = ctypes.c_void_p()
            cudart.cudaMalloc(ctypes.byref(dev_ptr), host_buf.nbytes)
            self.bindings.append(int(dev_ptr.value))

            info = {"dtype": dtype, "shape": shape, "host": host_buf, "device": dev_ptr}
            if self.engine.binding_is_input(i):
                self.input_info = info
            else:
                self.output_infos.append(info)

    def run(self, blob):
        arr = np.ascontiguousarray(blob, dtype=self.input_info["dtype"])
        np.copyto(self.input_info["host"], arr.ravel())

        # Kirim input dari RAM ke GPU -> jalankan engine -> ambil output ke RAM
        cudart.cudaMemcpyAsync(
            self.input_info["device"],
            ctypes.c_void_p(self.input_info["host"].ctypes.data),
            self.input_info["host"].nbytes,
            H2D,
            self.stream,
        )
        self.context.execute_async_v2(bindings=self.bindings, stream_handle=self.stream)
        for out in self.output_infos:
            cudart.cudaMemcpyAsync(
                ctypes.c_void_p(out["host"].ctypes.data),
                out["device"],
                out["host"].nbytes,
                D2H,
                self.stream,
            )
        cudart.cudaStreamSynchronize(self.stream)

        return [out["host"].reshape(out["shape"]).copy() for out in self.output_infos]

    def __del__(self):
        try:
            for item in ([self.input_info] if self.input_info else []) + self.output_infos:
                if item and item["device"].value:
                    cudart.cudaFree(item["device"])
            if self.stream.value:
                cudart.cudaStreamDestroy(self.stream)
        except Exception:
            pass

class Ml_Engine:
    def __init__(self, model=None, conf_thresh=0.7, nms_thresh=0.4,minimum_consecutive_frames: int = 1):
        if model is None:
            raise ValueError("Model path must be defined")

        self.trt = trtinference(model)
        self.input_type = np.dtype(self.trt.input_info["dtype"]).name

        self.conf_thresh = conf_thresh
        self.nms_thresh = nms_thresh
        self.tracker = ByteTrackTracker(
            minimum_consecutive_frames=minimum_consecutive_frames,
        )

    def pred(self, frame):
        h_real, w_real, _ = frame.shape
        x_fact, y_fact = w_real / 640.0, h_real / 640.0
        
        blob = cv.dnn.blobFromImage(frame, scalefactor=1/255.0, size=(640, 640), swapRB=True, crop=False)
        if 'float16' in self.input_type:
            blob = blob.astype(np.float16)

        outputs = self.trt.run(blob)
        output = np.squeeze(outputs[0]).astype(np.float32)
        
        if output.shape[0] < output.shape[1]:
            output = output.T  # (8400, 5)

        scores = np.max(output[:, 4:], axis=1)
        mask = scores > self.conf_thresh
        valid_preds = output[mask]

        # Default deteksi kosong (tetap wajib masuk tracker.update agar state waktu tracker jalan)
        sv_detections = sv.Detections.empty()

        if len(valid_preds) > 0:
            valid_scores = scores[mask]
            valid_cls_ids = np.argmax(valid_preds[:, 4:], axis=1)

            cx, cy, w_img, h_img = valid_preds[:, 0], valid_preds[:, 1], valid_preds[:, 2], valid_preds[:, 3]
            
            # Clipping koordinat agar tidak keluar batas resolusi gambar
            x1 = np.clip((cx - 0.5 * w_img) * x_fact, 0, w_real)
            y1 = np.clip((cy - 0.5 * h_img) * y_fact, 0, h_real)
            x2 = np.clip((cx + 0.5 * w_img) * x_fact, 0, w_real)
            y2 = np.clip((cy + 0.5 * h_img) * y_fact, 0, h_real)
            width = x2 - x1
            height = y2 - y1

            # 1. Format [x1, y1, width, height] khusus untuk OpenCV NMSBoxes
            boxes_xywh = np.column_stack((x1, y1, width, height)).tolist()
            # 2. Format [x1, y1, x2, y2] khusus untuk Supervision & Output
            boxes_xyxy = np.column_stack((x1, y1, x2, y2)).astype(np.float32)

            indices = cv.dnn.NMSBoxes(boxes_xywh, valid_scores.tolist(), self.conf_thresh, self.nms_thresh)

            if len(indices) > 0:
                idx = indices.flatten()
                sv_detections = sv.Detections(
                    xyxy=boxes_xyxy[idx],
                    confidence=valid_scores[idx].astype(np.float32),
                    class_id=valid_cls_ids[idx].astype(int)
                )

        # Update tracker di setiap frame (baik ada deteksi maupun kosong)
        tracked = self.tracker.update(sv_detections)

        # Susun output akhir list[dict] lengkap dengan track_id 
        detections = []
        if len(tracked) > 0:
            for i in range(len(tracked)):
                bx1, by1, bx2, by2 = tracked.xyxy[i].astype(int)
                track_id = int(tracked.tracker_id[i]) if tracked.tracker_id is not None else -1
                
                detections.append({
                    "track_id": track_id,
                    "class_id": int(tracked.class_id[i]),
                    "class_name": "pothole",
                    "confidence": round(float(tracked.confidence[i]), 2),
                    "x1": int(bx1),
                    "y1": int(by1),
                    "x2": int(bx2),
                    "y2": int(by2),
                    "w": int(bx2 - bx1),
                    "h": int(by2 - by1)
                })

        return detections
        
    def draw_box(self,detection_result:dict,frame:list)->None:
        if detection_result is not None:
            for box in detection_result:
                track_id, cls_name, x, y, w, h, confidence = [box[k] for k in ["track_id", "class_name", "x1", "y1", "w", "h", "confidence"]]
                x,y,w,h=int(x),int(y),int(w), int(h)
                cv.rectangle(frame, (x,y),(x+w,y+h),(0,255,0), 2)
                cv.putText(frame,f"{confidence:.2f}, track_id: {track_id}",(x, y - 10),cv.FONT_HERSHEY_SIMPLEX, 
                                        0.9,(0, 255, 0),2,)
                                