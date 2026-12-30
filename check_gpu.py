"""Run:  python check_gpu.py
Batata hai ki PyTorch aapki NVIDIA GPU (RTX 4050) dekh pa raha hai ya nahi."""
import platform
import sys

print("Python        :", sys.version.split()[0], f"({platform.system()})")
try:
    import torch
except ImportError:
    sys.exit("X  PyTorch install nahi hai. README.md ka Step 3 karo.")

print("PyTorch       :", torch.__version__)
print("CUDA build    :", torch.version.cuda or "NONE (ye CPU-only PyTorch hai)")
ok = torch.cuda.is_available()
print("GPU mil gayi? :", ok)
if ok:
    p = torch.cuda.get_device_properties(0)
    print("GPU naam      :", p.name)
    print("GPU memory    :", round(p.total_memory / 1024**3, 1), "GB")
    # chhota speed test: GPU par ek bada multiplication
    import time
    a = torch.randn(4096, 4096, device="cuda")
    torch.cuda.synchronize()
    t = time.time()
    for _ in range(20):
        a @ a
    torch.cuda.synchronize()
    print("GPU test      : OK (20 matmul", round(time.time() - t, 2), "sec)")
else:
    print("\nX  GPU nahi dikh rahi. Sabse common wajah: Windows par 'pip install ultralytics' ne CPU-only PyTorch laga diya.")
    print("   Fix: pip uninstall torch torchvision -y   phir README.md Step 3 (CUDA wala command) chalao.")
    print("   Phir bhi na chale to: nvidia-smi chalao; command na mile to NVIDIA driver update karo.")

try:
    import ultralytics
    print("Ultralytics   :", ultralytics.__version__)
except ImportError:
    print("Ultralytics   : install nahi hai (pip install -r requirements.txt)")
