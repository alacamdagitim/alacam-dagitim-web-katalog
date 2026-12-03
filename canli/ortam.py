"""Proje kökündeki .env dosyasını (KAYIT=DEĞER satırları) ortam değişkenlerine yükler. Değerler hiçbir yere yazılmaz."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def env_yukle(path=None):
    """-> yüklenen anahtar adları (değerler değil). Zaten tanımlı değişkenlerin üzerine yazmaz."""
    path = Path(path or ROOT / ".env")
    adlar = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return adlar
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        if k.startswith("export "):
            k = k[7:].strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        if k and k not in os.environ:
            os.environ[k] = v
            adlar.append(k)
    return adlar
