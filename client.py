import psutil,socket,time,requests,dotenv,os,json
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import base64
dotenv.load_dotenv()

COMPUTER_ID = os.getenv("computer_id","NULL")
COMPUTER_NAME = socket.gethostname()
SECONDS_SLEEP = 30
API_KEY = os.getenv("API_key")
API_base = os.getenv("api_url",'')
def get_systring():
    mem = psutil.virtual_memory()
    dsk = psutil.disk_usage("/System/Volumes/Data")
    net = psutil.net_if_stats()
    return {
        "API_key":API_KEY,
        "CompID":COMPUTER_ID,
        "CompName":COMPUTER_NAME,
        "CPU_pct":round(psutil.cpu_percent(),4),
        "MEM_use":round(mem.used,4),
        "MEM_tot":round(mem.total,4),
        "DSK_use":round(dsk.used,4),
        "DSK_tot":round(dsk.total,4),
        "NET_con":[card for card in net if net[card].isup],
        "NET_use":[net[card].speed for card in net if net[card].isup],
        "SYS_ctm":time.time(),
        "SYS_tmz":time.timezone
    }
key = ""
with open('secret.key','rb') as file:
    key = base64.urlsafe_b64decode(file.read().strip())
aesgcm = AESGCM(key)
while True:
    sys_str = bytes(json.dumps(get_systring()),encoding='UTF-8')
    noonce = os.urandom(12)
    encrypted = base64.urlsafe_b64encode(noonce+aesgcm.encrypt(noonce,sys_str,None))
    req = requests.post(API_base,data=encrypted)
    if req.status_code != 202:
        print("!Error")
    time.sleep(SECONDS_SLEEP)