# ВРЕМЕННЫЙ скрипт: цепочка сертификатов api.github.com и корневой сертификат Sectigo для установки на iPad
import subprocess, re, urllib.request, os, hashlib
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout + subprocess.run(c, shell=True, capture_output=True, text=True).stderr
out = sh("echo | openssl s_client -connect api.github.com:443 -servername api.github.com -showcerts 2>/dev/null")
pems = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", out, re.S)
os.makedirs("/tmp/c", exist_ok=True)
for i, p in enumerate(pems):
    open(f"/tmp/c/{i}.pem", "w").write(p + "\n")
    print("CHAIN", i, sh(f"openssl x509 -in /tmp/c/{i}.pem -noout -subject -issuer").replace("\n", " | "))
last = f"/tmp/c/{len(pems)-1}.pem"
aia = re.search(r"CA Issuers - URI:(\S+)", sh(f"openssl x509 -in {last} -noout -text"))
print("AIA of last:", aia.group(1) if aia else None)
cands = ([aia.group(1)] if aia else []) + ["http://crt.sectigo.com/SectigoPublicServerAuthenticationRootE46.crt"]
os.makedirs("certs", exist_ok=True)
for url in cands:
    try:
        data = urllib.request.urlopen(url, timeout=20).read()
        open("/tmp/c/root.bin", "wb").write(data)
        form = "DER" if not data.startswith(b"-----") else "PEM"
        sh(f"openssl x509 -inform {form} -in /tmp/c/root.bin -out /tmp/c/root.pem")
        info = sh("openssl x509 -in /tmp/c/root.pem -noout -subject -issuer -dates -fingerprint -sha256").replace("\n", " | ")
        print("ROOT from", url, "::", info)
        # самоподписанный ли и подписывает ли последний сертификат цепочки
        print("  verify last-in-chain with this root:", sh(f"openssl verify -partial_chain -CAfile /tmp/c/root.pem {last}").strip())
        print("  self-signed check:", sh("openssl verify -CAfile /tmp/c/root.pem /tmp/c/root.pem").strip())
        sh("openssl x509 -in /tmp/c/root.pem -outform DER -out certs/sectigo-root-e46.der")
        print("  saved certs/sectigo-root-e46.der sha256:", hashlib.sha256(open("certs/sectigo-root-e46.der","rb").read()).hexdigest())
        break
    except Exception as e:
        print("ROOT FAIL", url, e)
