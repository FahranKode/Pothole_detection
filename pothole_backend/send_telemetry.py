import os
import time
import sqlite3
import threading
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv
load_dotenv()

# ==========================================
# KONFIGURASI SUPABASE (PROYEK: pothole database)
# ==========================================
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
BUCKET_NAME = os.getenv("BUCKET_NAME")
TABLE_NAME = os.getenv("TABLE_NAME")
LOCAL_DB_PATH = "antrean_pothole.db"


class PotholeUploader:
    def __init__(self, device_id: str = "JETSON_UNIT_01"):
        self.device_id = device_id
        self._init_local_db()
        self._running = True

        self.worker_thread = threading.Thread(target=self._upload_worker, daemon=True)
        self.worker_thread.start()

    def _init_local_db(self):
        conn = sqlite3.connect(LOCAL_DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                image_path TEXT,
                latitude REAL,
                longitude REAL,
                confidence REAL,
                detected_at TEXT,
                status TEXT DEFAULT 'PENDING'
            )
        """)
        conn.commit()
        conn.close()

    def tambah_ke_antrean(self, image_path: str, latitude: float, longitude: float, confidence: float):
        detected_at = datetime.now(timezone.utc).isoformat()
        conn = sqlite3.connect(LOCAL_DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO queue (image_path, latitude, longitude, confidence, detected_at, status)
            VALUES (?, ?, ?, ?, ?, 'PENDING')
        """, (image_path, latitude, longitude, confidence, detected_at))
        conn.commit()
        conn.close()
        print(f"[ANTREAN] Laporan disimpan lokal ({latitude}, {longitude}) -> menunggu unggah.")

    def _upload_worker(self):
        retry_delay = 2

        while self._running:
            conn = sqlite3.connect(LOCAL_DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, image_path, latitude, longitude, confidence, detected_at
                FROM queue WHERE status = 'PENDING' ORDER BY id ASC LIMIT 1
            """)
            row = cursor.fetchone()
            conn.close()

            if not row:
                time.sleep(1)
                continue

            row_id, image_path, lat, lon, conf, detected_at = row

            if not os.path.exists(image_path):
                self._update_status(row_id, "FILE_MISSING")
                continue

            try:
                # 1. Buat nama file unik di cloud
                cloud_filename = f"{self.device_id}_{int(time.time())}_{row_id}.jpg"

                # 2. Unggah foto ke Supabase Storage via REST API
                storage_url = f"{SUPABASE_URL}/storage/v1/object/{BUCKET_NAME}/{cloud_filename}"
                storage_headers = {
                    "apikey": SUPABASE_KEY,
                    "Content-Type": "image/jpeg"
                }
                if SUPABASE_KEY.startswith("eyJ"):
                    storage_headers["Authorization"] = f"Bearer {SUPABASE_KEY}"

                with open(image_path, "rb") as f:
                    print("UPLOAD STORAGE")
                    res_img = requests.post(storage_url, headers=storage_headers, data=f, timeout=15)
                    res_img.raise_for_status()
                    print("UPLOAD SUCCESS")

                # 3. Dapatkan tautan publik foto tersebut
                public_url = f"{SUPABASE_URL}/storage/v1/object/public/{BUCKET_NAME}/{cloud_filename}"

                # 4. Masukkan metadata + URL foto ke tabel database Supabase
                db_url = f"{SUPABASE_URL}/rest/v1/{TABLE_NAME}"
                db_headers = {
                    "apikey": SUPABASE_KEY,
                    "Content-Type": "application/json",
                    "Prefer": "return=minimal"
                }
                if SUPABASE_KEY.startswith("eyJ"):
                    db_headers["Authorization"] = f"Bearer {SUPABASE_KEY}"

                payload = {
                    "device_id": self.device_id,
                    "created_at": detected_at,
                    "latitude": lat,
                    "longitude": lon,
                    "confidence": round(conf, 4),
                    "image_url": public_url
                }
                print("INSERT DATABASE")
                res_db = requests.post(db_url, headers=db_headers, json=payload, timeout=15)
                print("Insert database complete")
                res_db.raise_for_status()

                # 5. Tandai terkirim & hapus foto sementara di Jetson
                self._update_status(row_id, "SENT")
                os.remove(image_path)
                retry_delay = 2
                print(f"[CLOUD SUKSES] ID #{row_id} terkirim ke Supabase! URL: {public_url}")

            except Exception as e:
                print(f"[CLOUD GAGAL] Sinyal bermasalah / error ({e}). Coba lagi dalam {retry_delay} detik...")
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 60)

    def _update_status(self, row_id: int, status: str):
        conn = sqlite3.connect(LOCAL_DB_PATH)
        cursor = conn.cursor()
        cursor.execute("UPDATE queue SET status = ? WHERE id = ?", (status, row_id))
        conn.commit()
        conn.close()

    def stop(self):
        self._running = False