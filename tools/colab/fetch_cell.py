# Colab cell (D-210): fetch the training inputs from the private Kaggle dataset into /content/nizam-finetune.
# Needs the owner's Kaggle API token in Colab's Secrets (key icon on the left) as KAGGLE_API_TOKEN, with notebook access
# switched on. The token is read from Secrets only: never printed, never written into the notebook.
import io
import os
import urllib.request
import zipfile

from google.colab import userdata

DATASET = os.environ.get("NIZAM_DATASET", "bilalahmad11222332/nizam-colab-20261130")
req = urllib.request.Request(f"https://www.kaggle.com/api/v1/datasets/download/{DATASET}",
                             headers={"Authorization": f"Bearer {userdata.get('KAGGLE_API_TOKEN')}",
                                      "User-Agent": "nizam-colab"})
with urllib.request.urlopen(req, timeout=600) as r:
    body = r.read()
os.makedirs("/content/nizam-finetune", exist_ok=True)
zipfile.ZipFile(io.BytesIO(body)).extractall("/content/nizam-finetune")
print({f: os.path.getsize(f"/content/nizam-finetune/{f}") for f in sorted(os.listdir("/content/nizam-finetune"))})
