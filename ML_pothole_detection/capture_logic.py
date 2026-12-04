import time 
from typing import Any
import cv2 as cv
import os

class PotholeCaptureManager:
    def __init__(self, timeout:float, roi_top:float, roi_bottom:float, high_conf:float, min_conf):
        self.store: dict[int, dict[str, Any]] = {}
        self.timeout = timeout
        self.roi_top = roi_top
        self.roi_bottom = roi_bottom
        self.min_conf = min_conf
        self.high_conf = high_conf
    def _is_triggered(self, det: dict[str, Any], frame_height: int) -> bool:
        conf = det.get("confidence", 0.0)
        y1 = det.get("y1")
        y2 = det.get("y2")

        if y1 is None or y2 is None:
            return False

        center_y = (y1 + y2) / 2
        in_roi = ((frame_height * self.roi_top)<= center_y<= (frame_height * self.roi_bottom))
        return (in_roi and conf >= self.min_conf) or (conf >= self.high_conf)
    
    def capture_pict(self,path, time):
            if os.path.exists(path):
                name_file=time
                os.path.join(path, name_file)
                cv.imwrite()

    
    def process_frame(self, detections: list[dict[str, Any]], frame_height: int) -> list[dict[str,any]]:
        now = time.time()

        # 1. Kumpulkan ID aktif di frame ini (abaikan -1 / None)
        current_frame_ids = { det["track_id"]for det in detections 
        if det.get("track_id") is not None and det["track_id"] != -1}

        # 2. Hapus dari self.store jika hilang dari frame > timeout
        expired_ids = [
            tid
            for tid, data in self.store.items()
            if tid not in current_frame_ids and (now - data["last_seen"] > self.timeout)
        ]
        for tid in expired_ids:
            del self.store[tid]

        should_screenshot = False

        # 3. Update state & cek trigger
        triggered_event=[]
        for det in detections:
            tid = det.get("track_id")
            if tid is None or tid == -1:
                continue

            if tid not in self.store:
                self.store[tid] = {"last_seen": now, "captured": False}
            else:
                self.store[tid]["last_seen"] = now

            if not self.store[tid]["captured"] and self._is_triggered(det, frame_height):
                should_screenshot = True
                self.store[tid]["captured"] = True
                triggered_event.append({**det,"captured_at": now})
                
        return triggered_event
    def capture_pict(self,save_dir:str, time:float,frame)->str:
            os.makedirs(save_dir, exist_ok=True)
            name_file=f"damage_road_{int(time*1000)}.jpg"
            path_img=os.path.join(save_dir, name_file)
            cv.imwrite(path_img,frame, [int(cv.IMWRITE_JPEG_QUALITY), 80])
            return path_img