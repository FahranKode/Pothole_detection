"""Load config.yaml and optionally override settings from the command line.
Compatible with Python 3.6.
"""
import argparse
import os
import yaml


def load_config(file_name: str) -> dict:
    if not os.path.isfile(file_name):
        raise FileNotFoundError("File konfigurasi tidak ditemukan: {}".format(file_name))
    with open(file_name, "r") as f:
        cfg = yaml.safe_load(f)
    if not isinstance(cfg, dict):
        raise ValueError("Konfigurasi YAML harus berisi dictionary")
    return cfg


def load_and_overide_config(yaml_name: str) -> dict:
    """Read YAML and override selected values using terminal arguments."""
    parser = argparse.ArgumentParser(description="Konfigurasi deteksi pothole")
    parser.add_argument("--config", type=str, default=yaml_name)
    parser.add_argument("--conf", type=float, help="Override confidence threshold")
    parser.add_argument("--nms_conf", type=float, help="Override NMS threshold")
    parser.add_argument("--port", type=str, help="Override port serial GPS")
    parser.add_argument("--source", type=str, help="Indeks kamera atau path video")
    parser.add_argument("--save_dir", type=str, help="Override direktori gambar")
    parser.add_argument("--model", type=str, help="Override path TensorRT engine")
    args = parser.parse_args()

    cfg = load_config(args.config)
    for section in ("model", "gps", "camera", "capture"):
        if not isinstance(cfg.get(section), dict):
            raise ValueError("Bagian '{}' tidak ada atau tidak valid di YAML".format(section))

    for name, value in (("conf", args.conf), ("nms_conf", args.nms_conf)):
        if value is not None and not (0.0 <= value <= 1.0):
            parser.error("--{} harus antara 0 dan 1".format(name))

    if args.conf is not None:
        cfg["model"]["conf_threshold"] = args.conf
    if args.nms_conf is not None:
        cfg["model"]["nms_threshold"] = args.nms_conf
    if args.port is not None:
        cfg["gps"]["port"] = args.port
    if args.source is not None:
        cfg["camera"]["source"] = int(args.source) if args.source.isdigit() else args.source
    if args.save_dir is not None:
        cfg["capture"]["save_dir"] = args.save_dir
    if args.model is not None:
        cfg["model"]["path"] = args.model
    return cfg
