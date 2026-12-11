import yaml
import argparse
import os 

def load_config(file_name:str):
    with open(file_name, "r") as f:
        cfg=yaml.safe_load(f)
        return cfg

def load_and_overide_config(yaml_name:str)->dict:
    '''make an argument to change config.yaml value in terminal'''
    parser=argparse.ArgumentParser(description="")
    parser.add_argument("--config", type=str, default=yaml_name)
    parser.add_argument("--conf", type=float, help="Override confidence threshold")
    parser.add_argument("--nms_conf", type=float, help="Overide nms conf")
    parser.add_argument("--port", type=str, help="Override port serial GPS")
    parser.add_argument("--source", type=str, help="Override sumber kamera (0 atau path video .mp4)")
    parser.add_argument("--save_dir", type=str, help="Overide default path")
    args = parser.parse_args()

    if not os.path.exists(args.config):
        raise FileNotFoundError(f"File konfigurasi tidak ditemukan: {args.config}")

    with open(args.config, "r") as f:
        cfg = yaml.safe_load(f)

    #make logic for handle overide value from terminal 
    if args.conf is not None:
        cfg["model"]["conf_threshold"] = args.conf
    if args.port is not None:
        cfg["gps"]["port"] = args.port
    if args.source is not None:
        cfg["camera"]["source"] = int(args.source) if args.source.isdigit() else args.source
    if args.nms_conf is not None:
        cfg["model"]["nms_threshold"]=args.nms_conf
    if args.save_dir is not None:
        cfg["capture"]["save_dir"]=args.save_dir
    return cfg
