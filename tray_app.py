import pystray
from PIL import Image, ImageDraw
import socket
import qrcode
import os
import webbrowser
import sys

USE_HTTPS = os.environ.get('USE_HTTPS', '0') == '1'

def get_lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

def create_icon_image():
    # สร้าง Icon สี่เหลี่ยม 64x64 สีม่วง-ฟ้า
    img = Image.new('RGB', (64, 64), '#667eea')
    draw = ImageDraw.Draw(img)
    draw.ellipse([12, 20, 52, 52], fill='white')
    draw.ellipse([20, 12, 44, 32], fill='white')
    return img

def get_base_url():
    scheme = "https" if USE_HTTPS else "http"
    return f"{scheme}://{get_lan_ip()}:5000"

def show_qr(icon, item):
    qr = qrcode.make(get_base_url())
    qr.show()

def open_browser(icon, item):
    webbrowser.open(get_base_url())

def exit_app(icon, item):
    icon.stop()
    sys.exit(0)

def main():
    icon_image = create_icon_image()
    base_url = get_base_url()
    
    menu = pystray.Menu(
        pystray.MenuItem(f"🌐 {base_url}", lambda: None),
        pystray.MenuItem("📱 Show QR Code", show_qr),
        pystray.MenuItem("🌐 Open Browser", open_browser),
        pystray.MenuItem("Exit", exit_app)
    )
    
    icon = pystray.Icon("WindyPrivateCloud", icon_image, f"Windy Private Cloud ({base_url})", menu)
    print(f"[System Tray] Windy Private Cloud running at {base_url}")
    icon.run()

if __name__ == '__main__':
    main()
