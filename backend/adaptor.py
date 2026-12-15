
def send_to_uploader(payload, uploader):
    gps_data=payload["gps"]
    uploader.tambah_ke_antrean(image_path=payload["image_path"],latitude=gps_data["latitude"],
                               longitude=gps_data["longitude"], confidence=payload["confidence"])
