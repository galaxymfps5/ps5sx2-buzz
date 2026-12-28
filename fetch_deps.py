import os, subprocess, urllib.request, zipfile

GH = "https://" + "github.com/"
RAW = "https://" + "raw." + "githubusercontent.com/"

def dl(url, dest):
    print("Downloading:", url)
    urllib.request.urlretrieve(url, dest)

os.makedirs("deps/agc-symbols", exist_ok=True)

if not os.path.exists("/opt/ps5-payload-sdk"):
    dl(GH + "ps5-payload-dev/sdk/releases/latest/download/ps5-payload-sdk.zip", "/tmp/sdk.zip")
    subprocess.run(["sudo", "unzip", "-q", "-d", "/opt", "/tmp/sdk.zip"], check=True)

if not os.path.exists("deps/sdk285"):
    subprocess.run(["cp", "-a", "/opt/ps5-payload-sdk", "deps/sdk285"], check=True)
    dl(RAW + "DNNDHH/PS5-3.20_Libs/main/libSceAgc.c", "deps/agc-symbols/libSceAgc.c")
    dl(RAW + "DNNDHH/PS5-3.20_Libs/main/libSceAgcDriver.c", "deps/agc-symbols/libSceAgcDriver.c")
    subprocess.run(["python3", "ps5/tools/generate-agc-imports.py", "deps/agc-symbols", "deps/sdk285/target/lib"], check=True)

repos = [
    ("biojppm/rapidyaml", "deps/ryml", "0cd25a1", True),
    ("KhronosGroup/glslang", "deps/glslang", "275822a", False),
    ("google/shaderc", "deps/shaderc", "v2026.2", False),
    ("mihawk-99/PS5_Vulkan", "deps/PS5_Vulkan", "3f3ee69", False),
    ("mihawk-99/PS5_PayloadSDK", "deps/PS5_PayloadSDK", None, False),
    ("mihawk-99/PS5_Mesa", "deps/PS5_Mesa", None, False),
]

for repo, folder, rev, rec in repos:
    if not os.path.exists(folder):
        cmd = ["git", "clone"] + (["--recursive"] if rec else []) + [GH + repo + ".git", folder]
        subprocess.run(cmd, check=True)
        if rev:
            subprocess.run(["git", "-C", folder, "checkout", rev], check=True)
            if rec:
                subprocess.run(["git", "-C", folder, "submodule", "update", "--init", "--recursive"], check=True)

print("ALL DEPENDENCIES DOWNLOADED!")
