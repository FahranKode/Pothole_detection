import cv2 as cv
from ML_pothole_detection.inference.ml_engine import Ml_Engine
import numpy as np
from ML_pothole_detection.sensor.gps_module import GPS
from ML_pothole_detection.utils.config_read import load_and_overide_config
from ML_pothole_detection.capture.capture_logic import PotholeCaptureManager
from pothole_backend.send_telemetry import PotholeUploader
from pothole_backend.adaptor import send_to_uploader

#call yaml fumcion to read and parse the argument (case in terminal)
cfg=load_and_overide_config(yaml_name='config/config.yaml')
capture=PotholeCaptureManager(timeout=cfg["capture"]["timeout"],roi_top=cfg["capture"]["roi_top"],roi_bottom=cfg["capture"]
                              ["roi_bottom"],high_conf=cfg["capture"]["high_conf"], min_conf=cfg["capture"]["min_conf"])
upload=PotholeUploader()
#call ml_engine to run inferences (costum .engine)
engine = Ml_Engine(
    model=cfg["model"]["path"],
    conf_thresh=cfg["model"]["conf_threshold"],
    nms_thresh=cfg["model"]["nms_threshold"]
)

#call GPS to read
gps=GPS(port=cfg["gps"]["port"], baudrate=9600)
gps.start()

#capture the frame from camera (device)
cap = cv.VideoCapture(r"C:\Users\Asus\Videos\Screen Recordings\Screen Recording 2026-11-16 132822.mp4")

while cap.isOpened():
    succes, frame = cap.read() #read frame
    
    
    #handle if camera can't read
    if not succes or frame is None:
        print("Video selesai atau gagal dibaca.")
        break

    frame_height=frame.shape[0] 
    Boxes = engine.pred(frame)
    engine.draw_box(detection_result=Boxes, frame=frame)
    events=capture.process_frame(detections=Boxes,frame_height=frame_height)
    # location:dict=gps.get_location()                     
    for event in events:
        img_path=capture.capture_pict(save_dir=cfg["capture"]["save_dir"], time=event["captured_at"],frame=frame)
        payload={**event, "gps":gps.get_location(), "image_path":img_path}
        print(payload)
        send_to_uploader(payload=payload,uploader=upload)


    cv.imshow("frame", frame)

    # Gunakan waitKey(1) agar video jalan otomatis, tekan 'q' untuk berhenti
    if cv.waitKey(1) & 0xFF == ord("q"):
        break
    
cap.release()
gps.stop()
cv.destroyAllWindows()
