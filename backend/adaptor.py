"""
Kode ini diperuntukkan untuk menyambung fungsi yang dikerjakan oleh beberapa orang. Sehingga memudahkan 
pengerjaan dan perubahan pada data payload.


"""





def send_to_uploader(payload, uploader):
    gps_data=payload["gps"]
    uploader.tambah_ke_antrean(image_path=payload["image_path"],latitude=gps_data["latitude"],
                               longitude=gps_data["longitude"], confidence=payload["confidence"])
