import cv2 as cv
from ml_engine import Ml_engine
from gps_module import GPS

#capture the video through camera
cap=cv.VideoCapture(0)

model:str=""
ml=Ml_engine(model=model, conf_thresh=0.7, nms_thresh=0.4)


while True:
    succes, frame=cap.read()
    if not succes:
        print("failed to read the frame")
    boxes=ml.pred(frame)

    #olah isi boxes
    if boxes is not None:
        for i,box in boxes: # -> [{},{},{}]
            box_extract=box[i]
            x=box_extract["x1"]
            y=box_extract["y1"]
            cls=box_extract["class_name"]
            w=box_extract["w"]
            h=box_extract["h"]
            cv.rectangle(frame,(x,y),(x+w,y+h),(0,255,0),2)
            cv.putText(frame,f"{cls}",(x,y-10),cv.FONT_HERSHEY_SIMPLEX,0.9,(0,255,0),2)

        #save image
        file_name="nama file"+".jpg"
        cv.imwrite(file_name,frame)

        #gps module
        gps=GPS()
        gps.get_location()