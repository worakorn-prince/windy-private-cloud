import datetime
import ipaddress
import shutil
import socket
import sys
from pathlib import Path

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption, BestAvailableEncryption

CERT_DIR = Path("ssl")
CA_KEY_FILE = CERT_DIR / "rootCA.key"
CA_CERT_FILE = CERT_DIR / "rootCA.pem"
CA_PUBLIC_FILE = CERT_DIR / "windy-private-cloud-root.crt"
CERT_FILE = CERT_DIR / "cert.pem"
KEY_FILE = CERT_DIR / "key.pem"
STATIC_CA_COPY = Path("static") / "windy-private-cloud-root.crt"

CA_DAYS = 3650
SERVER_DAYS = 825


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


def name_of(common_name):
    return x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "TH"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Windy Private Cloud"),
        x509.NameAttribute(NameOID.COMMON_NAME, common_name),
    ])


def generate_key(bits=2048):
    return rsa.generate_private_key(public_exponent=65537, key_size=bits)


def write_key(key, path, encrypt=False):
    CERT_DIR.mkdir(exist_ok=True)
    with open(path, "wb") as f:
        f.write(key.private_bytes(
            encoding=Encoding.PEM,
            format=PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=BestAvailableEncryption(b"windyprivatecloud") if encrypt else NoEncryption(),
        ))


def ensure_ca():
    """Load or create the local root CA. Returns (ca_cert, ca_key)."""
    if CA_CERT_FILE.exists() and CA_KEY_FILE.exists():
        with open(CA_CERT_FILE, "rb") as f:
            ca_cert = x509.load_pem_x509_certificate(f.read())
        with open(CA_KEY_FILE, "rb") as f:
            ca_key = serialization.load_pem_private_key(f.read(), password=b"windyprivatecloud")
        return ca_cert, ca_key

    print("[SSL] Creating local Root CA (one time)...")
    ca_key = generate_key(4096)
    now = datetime.datetime.now(datetime.timezone.utc)
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(name_of("Windy Private Cloud Root CA"))
        .issuer_name(name_of("Windy Private Cloud Root CA"))
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=CA_DAYS))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(x509.KeyUsage(
            digital_signature=True, key_cert_sign=True, crl_sign=True,
            content_commitment=False, key_encipherment=False,
            data_encipherment=False, key_agreement=False,
            encipher_only=False, decipher_only=False), critical=True)
        .sign(ca_key, hashes.SHA256())
    )
    write_key(ca_key, CA_KEY_FILE, encrypt=True)
    with open(CA_CERT_FILE, "wb") as f:
        f.write(ca_cert.public_bytes(Encoding.PEM))
    with open(CA_PUBLIC_FILE, "wb") as f:
        f.write(ca_cert.public_bytes(Encoding.DER))
    print(f"[SSL] Root CA created: {CA_CERT_FILE}")
    return ca_cert, ca_key


def server_cert_up_to_date(ca_cert):
    """Check existing server cert exists and covers the current LAN IP."""
    if not (CERT_FILE.exists() and KEY_FILE.exists()):
        return False
    try:
        with open(CERT_FILE, "rb") as f:
            cert = x509.load_pem_x509_certificate(f.read())
        if cert.issuer != ca_cert.subject:
            return False
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        covered_ips = {str(ip) for ip in san.get_values_for_type(x509.IPAddress)}
        needed_ips = {"127.0.0.1", get_lan_ip()}
        return needed_ips.issubset(covered_ips)
    except Exception:
        return False


def issue_server_cert(ca_cert, ca_key):
    lan_ip = get_lan_ip()
    ips = sorted({ipaddress.ip_address("127.0.0.1"), ipaddress.ip_address(lan_ip)})
    print(f"[SSL] Issuing server certificate for: localhost, 127.0.0.1, {lan_ip}")

    key = generate_key(2048)
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name_of("Windy Private Cloud"))
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=SERVER_DAYS))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(
            digital_signature=True, key_encipherment=True, key_agreement=True,
            content_commitment=False, key_cert_sign=False, crl_sign=False,
            data_encipherment=False, encipher_only=False, decipher_only=False), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectAlternativeName(
            [x509.DNSName("localhost")] + [x509.IPAddress(ip) for ip in ips]), critical=False)
        .sign(ca_key, hashes.SHA256())
    )
    write_key(key, KEY_FILE)
    with open(CERT_FILE, "wb") as f:
        f.write(cert.public_bytes(Encoding.PEM))


def main():
    try:
        ca_cert, ca_key = ensure_ca()
    except ModuleNotFoundError:
        print("[SSL] Error: 'cryptography' package is required (pip install cryptography)")
        sys.exit(1)

    if server_cert_up_to_date(ca_cert):
        print(f"[SSL] Server certificate already valid for current IP: {CERT_FILE}")
    else:
        issue_server_cert(ca_cert, ca_key)
        print(f"[SSL] Server certificate created: {CERT_FILE}")

    CERT_DIR.mkdir(exist_ok=True)
    shutil.copy(CA_PUBLIC_FILE, STATIC_CA_COPY)
    print(f"[SSL] CA public certificate copied to: {STATIC_CA_COPY}")
    print("[SSL] Next step to remove browser warnings:")
    print("       Windows : run  start_server.bat trust")
    print(f"       Phones  : open http://<server-ip>:5000/static/windy-private-cloud-root.crt and install it")


if __name__ == "__main__":
    main()
