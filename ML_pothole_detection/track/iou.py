import numpy as np


def xyah_to_xyxy(mean):
    x, y, a, h = mean[:4]
    w = a * h
    x1 = x - (w / 2.0)
    y1 = y - (h / 2.0)
    x2 = x + (w / 2.0)
    y2 = y + (h / 2.0)
    return np.array([x1, y1, x2, y2], dtype=np.float32)


def xyxy_to_xyah(bbox):
    x1, y1, x2, y2 = bbox
    w = x2 - x1
    h = y2 - y1
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    a = w / max(float(h), 1e-5)
    return np.array([cx, cy, a, h], dtype=np.float32)


def compare(bboxA, bboxB):
    bboxA = np.asarray(bboxA, dtype=np.float32)
    bboxB = np.asarray(bboxB, dtype=np.float32)

    if len(bboxA) == 0 or len(bboxB) == 0:
        return np.zeros((len(bboxA), len(bboxB)), dtype=np.float32)

    bboxA = np.expand_dims(bboxA, axis=1)
    bboxB = np.expand_dims(bboxB, axis=0)

    xx1 = np.maximum(bboxA[..., 0], bboxB[..., 0])
    yy1 = np.maximum(bboxA[..., 1], bboxB[..., 1])
    xx2 = np.minimum(bboxA[..., 2], bboxB[..., 2])
    yy2 = np.minimum(bboxA[..., 3], bboxB[..., 3])

    area_inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
    areaA = (bboxA[..., 2] - bboxA[..., 0]) * (bboxA[..., 3] - bboxA[..., 1])
    areaB = (bboxB[..., 2] - bboxB[..., 0]) * (bboxB[..., 3] - bboxB[..., 1])

    areaUnion = areaA + areaB - area_inter
    return area_inter / (areaUnion + 1e-5)