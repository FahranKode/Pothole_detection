from ML_pothole_detection.tracking.kalman_filter import kalmanfilter
from ML_pothole_detection.tracking.iou import xyah_to_xyxy, xyxy_to_xyah, compare
import numpy as np
from scipy.optimize import linear_sum_assignment


class STrack:
    _next_id = 1

    def __init__(self, bbox_xyxy, score, class_id=0):
        self.track_id = STrack._next_id
        STrack._next_id += 1

        self.score = float(score)
        self.class_id = int(class_id)
        self.mean = None
        self.covarians = None
        self.is_activated = False
        self.lost_frames = 0

        self._init_bbox = np.asarray(bbox_xyxy, dtype=np.float32)
        self.curr_bbox = np.asarray(bbox_xyxy, dtype=np.float32)  # Simpan box asli dari ML

    def activate(self, kf):
        self.mean, self.covarians = kf.initiate(xyxy_to_xyah(self._init_bbox))
        self.curr_bbox = self._init_bbox.copy()
        self.is_activated = True
        self.lost_frames = 0

    def predict(self, kf):
        if self.mean[7] + self.mean[3] <= 0:
            self.mean[7] = 0.0
        # Redam kecepatan pembesaran ukuran (vh) saat objek hilang agar kotak prediksi tidak balon
        if self.lost_frames > 0:
            self.mean[7] *= 0.5
        self.mean, self.covarians = kf.pred(self.mean, self.covarians)
        self.lost_frames += 1

    def update(self, kf, bbox_xyxy, score):
        bbox_arr = np.asarray(bbox_xyxy, dtype=np.float32)
        self.mean, self.covarians = kf.update(
            self.mean, self.covarians, xyxy_to_xyah(bbox_arr)
        )
        self.curr_bbox = bbox_arr  # Perbarui dengan koordinat asli ML
        self.score = float(score)
        self.is_activated = True
        self.lost_frames = 0

    @property
    def xyxy(self):
        # Dipakai untuk pencocokan IoU di _match()
        if self.mean is None:
            return self._init_bbox
        return xyah_to_xyxy(self.mean)

class ByteTracker:
    def __init__(
    self,
    track_thresh=0.35,
    low_thresh=0.20,
    iou_thresh=0.20,
    lost_track_buffer=25):
        self.track_thresh = track_thresh
        self.low_thresh = low_thresh
        self.iou_thresh = iou_thresh
        self.max_time_lost = lost_track_buffer

        self.kf = kalmanfilter(wpos=20, wvel=160)
        self.tracked_stracks = []
        self.lost_stracks = []

    def _match(self, stracks, det_boxes, iou_thresh):
        if len(stracks) == 0 or len(det_boxes) == 0:
            return [], list(range(len(stracks))), list(range(len(det_boxes)))

        pred_boxes = [t.xyxy for t in stracks]
        iou_mat = compare(pred_boxes, det_boxes)
        cost_matrix = 1.0 - iou_mat

        row_ind, col_ind = linear_sum_assignment(cost_matrix)

        matches = []
        unmatched_tracks = set(range(len(stracks)))
        unmatched_dets = set(range(len(det_boxes)))

        for r, c in zip(row_ind, col_ind):
            if iou_mat[r, c] >= iou_thresh:
                matches.append((r, c))
                unmatched_tracks.discard(r)
                unmatched_dets.discard(c)

        return matches, list(unmatched_tracks), list(unmatched_dets)

    def update(self, boxes_xyxy, scores, class_ids=None):
        boxes_xyxy = np.asarray(boxes_xyxy, dtype=np.float32)
        scores = np.asarray(scores, dtype=np.float32)
        if class_ids is None:
            class_ids = np.zeros(len(boxes_xyxy), dtype=int)

        high_mask = scores >= self.track_thresh
        low_mask = (scores >= self.low_thresh) & (~high_mask)

        high_boxes, high_scores, high_cls = boxes_xyxy[high_mask], scores[high_mask], class_ids[high_mask]
        low_boxes, low_scores = boxes_xyxy[low_mask], scores[low_mask]

        strack_pool = self.tracked_stracks + self.lost_stracks
        for trk in strack_pool:
            trk.predict(self.kf)

        matches_1, u_tracks_1, u_high_dets = self._match(strack_pool, high_boxes, self.iou_thresh)

        activated_stracks = []
        for trk_idx, det_idx in matches_1:
            trk = strack_pool[trk_idx]
            trk.update(self.kf, high_boxes[det_idx], high_scores[det_idx])
            activated_stracks.append(trk)

        rem_tracks = [strack_pool[i] for i in u_tracks_1]
        matches_2, u_tracks_2, _ = self._match(rem_tracks, low_boxes, iou_thresh=0.2)

        for trk_idx, det_idx in matches_2:
            trk = rem_tracks[trk_idx]
            trk.update(self.kf, low_boxes[det_idx], low_scores[det_idx])
            activated_stracks.append(trk)

        new_lost_stracks = []
        for trk_idx in u_tracks_2:
            trk = rem_tracks[trk_idx]
            if trk.lost_frames <= self.max_time_lost:
                new_lost_stracks.append(trk)

        for det_idx in u_high_dets:
            new_trk = STrack(high_boxes[det_idx], high_scores[det_idx], high_cls[det_idx])
            new_trk.activate(self.kf)
            activated_stracks.append(new_trk)

        self.tracked_stracks = activated_stracks
        self.lost_stracks = new_lost_stracks

        results = []
        for trk in self.tracked_stracks:
            # Gunakan trk.curr_bbox (kotak asli ML), bukan trk.xyxy (kotak Kalman)
            bx1, by1, bx2, by2 = trk.curr_bbox.astype(int)
            results.append({
                "track_id": trk.track_id,
                "class_id": trk.class_id,
                "class_name": "pothole",
                "confidence": round(trk.score, 2),
                "x1": int(bx1),
                "y1": int(by1),
                "x2": int(bx2),
                "y2": int(by2),
                "w": int(bx2 - bx1),
                "h": int(by2 - by1)
            })

        return results