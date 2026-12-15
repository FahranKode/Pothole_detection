import math
import time
import serial
import threading
import pynmea2

R_BUMI = 6371000.0          # Radius rata-rata bumi dalam meter
MAX_ESTIMASI_DETIK = 10.0   # Batas maksimal prediksi lurus saat sinyal GPS hilang (detik)
MIN_SPEED_MS = 0.5          # Abaikan noise kecepatan saat kendaraan diam (< 1.8 km/jam)


class GPS:
    def __init__(self, port: str, baudrate: int = 9600):
        self.port = port
        self.baudrate = baudrate
        self.running = False

        # Variabel state GPS & Dead Reckoning
        self.last_lat = None
        self.last_lon = None
        self.speed_ms = 0.0
        self.heading_deg = 0.0
        self.last_fix_time = 0.0

        self.lock = threading.Lock()

    def start(self):
        if not self.running:
            self.running = True
            self.thread = threading.Thread(
                target=self._read_loop,
                daemon=True
            )
            self.thread.start()

    def _read_loop(self):
        while self.running:
            try:
                with serial.Serial(self.port, self.baudrate, timeout=1) as ser:
                    while self.running:
                        try:
                            data = ser.readline().decode(
                                "ascii",
                                "replace"
                            ).strip()

                            # Mendukung $GPRMC maupun $GNRMC (multi-GNSS seperti NEO-M8N)
                            if data.startswith(("$GPRMC", "$GNRMC")):
                                msg = pynmea2.parse(data)

                                if msg.status == "A" and msg.latitude and msg.longitude:
                                    lat = float(msg.latitude)
                                    lon = float(msg.longitude)

                                    # Konversi kecepatan dari knot ke meter/detik
                                    spd_knots = float(msg.spd_over_grnd) if msg.spd_over_grnd is not None else 0.0
                                    speed_ms = spd_knots * 0.514444

                                    # Ambil sudut heading (0 - 359.9 derajat)
                                    heading = float(msg.true_course) if msg.true_course is not None else None

                                    with self.lock:
                                        # Jika modul tidak mengirim true_course saat bergerak, hitung dari titik sebelumnya
                                        if heading is None and self.last_lat is not None and speed_ms >= MIN_SPEED_MS:
                                            heading = self._hitung_bearing(self.last_lat, self.last_lon, lat, lon)

                                        self.last_lat = lat
                                        self.last_lon = lon
                                        self.speed_ms = speed_ms if speed_ms >= MIN_SPEED_MS else 0.0
                                        if heading is not None:
                                            self.heading_deg = heading
                                        self.last_fix_time = time.time()

                        except pynmea2.ParseError:
                            continue
                        except Exception as e:
                            print(f"GPS read error: {e}")

            except Exception as e:
                print(f"GPS connection error: {e}")
                time.sleep(3)

    def get_location(self):
        with self.lock:
            # Belum pernah mendapat sinyal GPS sama sekali sejak dinyalakan
            if self.last_lat is None or self.last_lon is None:
                return {
                    "latitude": None,
                    "longitude": None,
                    "status": False,
                    "mode": "NO_SIGNAL"
                }

            dt = time.time() - self.last_fix_time

            # 1. Sinyal GPS normal / masih segar (<= 1.5 detik)
            if dt <= 1.5:
                return {
                    "latitude": round(self.last_lat, 6),
                    "longitude": round(self.last_lon, 6),
                    "status": True,
                    "mode": "GPS_FIX"
                }

            # 2. Sinyal terputus sementara -> aktifkan proyeksi linear
            if dt <= MAX_ESTIMASI_DETIK:
                jarak_m = self.speed_ms * dt
                theta_rad = math.radians(self.heading_deg)
                lat0_rad = math.radians(self.last_lat)

                delta_lat = (jarak_m * math.cos(theta_rad) / R_BUMI) * (180.0 / math.pi)
                delta_lon = (jarak_m * math.sin(theta_rad) / (R_BUMI * math.cos(lat0_rad))) * (180.0 / math.pi)

                return {
                    "latitude": round(self.last_lat + delta_lat, 6),
                    "longitude": round(self.last_lon + delta_lon, 6),
                    "status": True,
                    "mode": "ESTIMASI_LINEAR"
                }

            # 3. Sinyal hilang lebih dari batas waktu maksimal -> hentikan estimasi
            return {
                "latitude": None,
                "longitude": None,
                "status": False,
                "mode": "NO_SIGNAL"
            }

    @staticmethod
    def _hitung_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dlambda = math.radians(lon2 - lon1)
        x = math.sin(dlambda) * math.cos(phi2)
        y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
        return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0

    def stop(self):
        self.running = False
        if hasattr(self, "thread"):
            self.thread.join(timeout=1)