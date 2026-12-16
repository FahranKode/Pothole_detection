import cv2 as cv
import numpy as np
import onnxruntime as ort
from ML_pothole_detection.tracking.byte_tracker import ByteTracker


class Ml_Engine:
    def __init__(
        self,
        model=None,
        conf_thresh=0.45,
        low_thresh=0.15,
        nms_thresh=0.4,
        iou_thresh=0.25,
        lost_track_buffer=120
    ):
        if model is None:
            raise ValueError("Model path must be defined")

        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        self.session = ort.InferenceSession(model, providers=providers)

        self.input_name = self.session.get_inputs()[0].name
        self.input_type = self.session.get_inputs()[0].type
        self.output_names = [out.name for out in self.session.get_outputs()]

        self.conf_thresh = conf_thresh
        self.low_thresh = low_thresh
        self.nms_thresh = nms_thresh

        # Menggunakan ByteTracker custom buatanmu sendiri
        self.tracker = ByteTracker(
            track_thresh=conf_thresh,
            low_thresh=low_thresh,
            iou_thresh=iou_thresh,
            lost_track_buffer=lost_track_buffer
        )

    def pred(self, frame):
        h_real, w_real, _ = frame.shape
        x_fact, y_fact = w_real / 640.0, h_real / 640.0

        blob = cv.dnn.blobFromImage(
            frame, scalefactor=1 / 255.0, size=(640, 640), swapRB=True, crop=False
        )
        if "float16" in self.input_type:
            blob = blob.astype(np.float16)

        outputs = self.session.run(self.output_names, {self.input_name: blob})
        output = np.squeeze(outputs[0]).astype(np.float32)

        if output.shape[0] < output.shape[1]:
            output = output.T  # (8400, 5)

        scores = np.max(output[:, 4:], axis=1)
        # Saring menggunakan low_thresh agar deteksi skor rendah ikut masuk ke Tahap 2 ByteTrack
        mask = scores >= self.low_thresh
        valid_preds = output[mask]

        final_boxes = np.empty((0, 4), dtype=np.float32)
        final_scores = np.empty((0,), dtype=np.float32)
        final_cls_ids = np.empty((0,), dtype=int)

        if len(valid_preds) > 0:
            valid_scores = scores[mask]
            valid_cls_ids = np.argmax(valid_preds[:, 4:], axis=1)

            cx, cy, w_img, h_img = (
                valid_preds[:, 0],
                valid_preds[:, 1],
                valid_preds[:, 2],
                valid_preds[:, 3],
            )

            # Clipping koordinat agar tidak keluar batas resolusi gambar
            x1 = np.clip((cx - 0.5 * w_img) * x_fact, 0, w_real)
            y1 = np.clip((cy - 0.5 * h_img) * y_fact, 0, h_real)
            x2 = np.clip((cx + 0.5 * w_img) * x_fact, 0, w_real)
            y2 = np.clip((cy + 0.5 * h_img) * y_fact, 0, h_real)
            width = x2 - x1
            height = y2 - y1

            boxes_xywh = np.column_stack((x1, y1, width, height)).tolist()
            boxes_xyxy = np.column_stack((x1, y1, x2, y2)).astype(np.float32)

            indices = cv.dnn.NMSBoxes(
                boxes_xywh, valid_scores.tolist(), self.low_thresh, self.nms_thresh
            )

            if len(indices) > 0:
                idx = indices.flatten()
                final_boxes = boxes_xyxy[idx]
                final_scores = valid_scores[idx].astype(np.float32)
                final_cls_ids = valid_cls_ids[idx].astype(int)

        # Update tracker di setiap frame (baik ada deteksi maupun kosong)
        # Output sudah berupa list[dict] siap masuk ke draw_box & capture_logic
        detections = self.tracker.update(final_boxes, final_scores, final_cls_ids)
        return detections

    def draw_box(self, detection_result, frame):
        if detection_result is not None:
            for box in detection_result:
                track_id, x, y, w, h, confidence = [
                    box[k] for k in ["track_id", "x1", "y1", "w", "h", "confidence"]
                ]
                x, y, w, h = int(x), int(y), int(w), int(h)
                cv.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv.putText(
                    frame,
                    "{:.2f}, track_id: {}".format(confidence, track_id),
                    (x, y - 10),
                    cv.FONT_HERSHEY_SIMPLEX,
                    0.9,
                    (0, 255, 0),
                    2,
                )