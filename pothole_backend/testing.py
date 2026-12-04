import time
import shutil
from send_telemetry import PotholeUploader

# 1. Inisialisasi uploader
uploader = PotholeUploader(device_id="JETSON_TEST_01")

# 2. Buat salinan gambar uji (karena file asli akan otomatis dihapus setelah sukses terkirim)
shutil.copy("C:\Users\Asus\Learning\Pothole_detection\road_damage\damage_road_1796203021733.jpg", "temp_capture_01.jpg")

# 3. Simulasikan sistem mendeteksi lubang pada koordinat tertentu
uploader.tambah_ke_antrean(
    image_path="temp_capture_01.jpg",
    latitude=-6.301521,
    longitude=106.652843,
    confidence=0.91
)


# 4. Tunggu beberapa detik agar background worker selesai mengunggah
print("Menunggu proses unggah selesai...")
time.sleep(8)
uploader.stop()