# Audit Report — NIETZSCHE2025
_Last updated:

**Output folder:** $OutDir
**Repo root:** $(C:\North_Star_Projects\agent-work ?? 'not detected')
**Docker present:** **True**
**WSL present:** **True**
**xAI reachability:** xAI /models HTTP status: A Using variable cannot be retrieved. A Using
variable can be used only with Invoke-Command,
Start-Job, or InlineScript in the script
workflow. When it is used with Invoke-Command,
the Using variable is valid only if the script
block is invoked on a remote computer.
At C:\North_Star_Projects\agent-work\scripts\aud
it-machine.ps1:109 char:22
+ ...  Safe-Run { & curl.exe -s -o NUL -w $fmt
-H ("Authorization: Bearer " ...
+                 ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
~~~~~~~~~~~~~~~~~~~~~~~~~~~
    + CategoryInfo          : InvalidOperation:
    (:) [], RuntimeException
    + FullyQualifiedErrorId : UsingWithoutInvok
   eCommand

## 1) System & Hardware
- **OS:** Microsoft Windows 11 Pro (version 10.0.26100, build 26100)
- **CPU:** 13th Gen Intel(R) Core(TM) i9-13950HX — logical: 32
- **Installed RAM:** 192 GB (module speed sample: 5600, 5600, 5600 MT/s)
- **GPUs:**
- Intel(R) UHD Graphics  2 GB VRAM
- NVIDIA RTX 5000 Ada Generation Laptop GPU  4 GB VRAM

### Storage (fixed disks)
- C:  Total: 3813.22 GB | Free: 3192.08 GB
- G:  Total: 3813.22 GB | Free: 3032.48 GB

### Time zone
- Pacific Standard Time

## 2) WSL
### \wsl --status\
D e f a u l t   D i s t r i b u t i o n :   U b u n t u

 D e f a u l t   V e r s i o n :   2




### \wsl --version\
W S L   v e r s i o n :   2 . 6 . 1 . 0

 K e r n e l   v e r s i o n :   6 . 6 . 8 7 . 2 - 1

 W S L g   v e r s i o n :   1 . 0 . 6 6

 M S R D C   v e r s i o n :   1 . 2 . 6 3 5 3

 D i r e c t 3 D   v e r s i o n :   1 . 6 1 1 . 1 - 8 1 5 2 8 5 1 1

 D X C o r e   v e r s i o n :   1 0 . 0 . 2 6 1 0 0 . 1 - 2 4 0 3 3 1 - 1 4 3 5 . g e - r e l e a s e

 W i n d o w s   v e r s i o n :   1 0 . 0 . 2 6 1 0 0 . 6 5 8 4




### \wsl -l -v\
    N A M E                             S T A T E                       V E R S I O N

 *   U b u n t u                         R u n n i n g                   2

     d o c k e r - d e s k t o p         R u n n i n g                   2




## 3) Docker
### \docker version\
Client:
 Version:           28.4.0
 API version:       1.51
 Go version:        go1.24.7
 Git commit:        d8eb465
 Built:             Wed Sep  3 20:59:40 2025
 OS/Arch:           windows/amd64
 Context:           desktop-linux

Server: Docker Desktop 4.46.0 (204649)
 Engine:
  Version:          28.4.0
  API version:      1.51 (minimum version 1.24)
  Go version:       go1.24.7
  Git commit:       249d679
  Built:            Wed Sep  3 20:57:37 2025
  OS/Arch:          linux/amd64
  Experimental:     false
 containerd:
  Version:          1.7.27
  GitCommit:        05044ec0a9a75232cad458027ca83437aae3f4da
 runc:
  Version:          1.2.5
  GitCommit:        v1.2.5-0-g59923ef
 docker-init:
  Version:          0.19.0
  GitCommit:        de40ad0


### \docker info\
Client:
 Version:    28.4.0
 Context:    desktop-linux
 Debug Mode: false
 Plugins:
  ai: Docker AI Agent - Ask Gordon (Docker Inc.)
    Version:  v1.9.11
    Path:     C:\Program Files\Docker\cli-plugins\docker-ai.exe
  buildx: Docker Buildx (Docker Inc.)
    Version:  v0.28.0-desktop.1
    Path:     C:\Program Files\Docker\cli-plugins\docker-buildx.exe
  cloud: Docker Cloud (Docker Inc.)
    Version:  v0.4.27
    Path:     C:\Program Files\Docker\cli-plugins\docker-cloud.exe
  compose: Docker Compose (Docker Inc.)
    Version:  v2.39.2-desktop.1
    Path:     C:\Program Files\Docker\cli-plugins\docker-compose.exe
  debug: Get a shell into any image or container (Docker Inc.)
    Version:  0.0.42
    Path:     C:\Program Files\Docker\cli-plugins\docker-debug.exe
  desktop: Docker Desktop commands (Docker Inc.)
    Version:  v0.2.0
    Path:     C:\Program Files\Docker\cli-plugins\docker-desktop.exe
  extension: Manages Docker extensions (Docker Inc.)
    Version:  v0.2.31
    Path:     C:\Program Files\Docker\cli-plugins\docker-extension.exe
  init: Creates Docker-related starter files for your project (Docker Inc.)
    Version:  v1.4.0
    Path:     C:\Program Files\Docker\cli-plugins\docker-init.exe
  mcp: Docker MCP Plugin (Docker Inc.)
    Version:  v0.18.0
    Path:     C:\Program Files\Docker\cli-plugins\docker-mcp.exe
  model: Docker Model Runner (Docker Inc.)
    Version:  v0.1.40
    Path:     C:\Program Files\Docker\cli-plugins\docker-model.exe
  sbom: View the packaged-based Software Bill Of Materials (SBOM) for an image (Anchore Inc.)
    Version:  0.6.0
    Path:     C:\Program Files\Docker\cli-plugins\docker-sbom.exe
  scout: Docker Scout (Docker Inc.)
    Version:  v1.18.3
    Path:     C:\Program Files\Docker\cli-plugins\docker-scout.exe

Server:
 Containers: 7
  Running: 3
  Paused: 0
  Stopped: 4
 Images: 10
 Server Version: 28.4.0
 Storage Driver: overlayfs
  driver-type: io.containerd.snapshotter.v1
 Logging Driver: json-file
 Cgroup Driver: cgroupfs
 Cgroup Version: 2
 Plugins:
  Volume: local
  Network: bridge host ipvlan macvlan null overlay
  Log: awslogs fluentd gcplogs gelf journald json-file local splunk syslog
 CDI spec directories:
  /etc/cdi
  /var/run/cdi
 Discovered Devices:
  cdi: docker.com/gpu=webgpu
 Swarm: inactive
 Runtimes: io.containerd.runc.v2 nvidia runc
 Default Runtime: runc
 Init Binary: docker-init
 containerd version: 05044ec0a9a75232cad458027ca83437aae3f4da
 runc version: v1.2.5-0-g59923ef
 init version: de40ad0
 Security Options:
  seccomp
   Profile: builtin
  cgroupns
 Kernel Version: 6.6.87.2-microsoft-standard-WSL2
 Operating System: Docker Desktop
 OSType: linux
 Architecture: x86_64
 CPUs: 32
 Total Memory: 94.13GiB
... (truncated 17 more lines)

> Full raw snapshots saved under: \docs/_machine_docs/NIETZSCHE2025/docker/\
> (\docker-ps-a.txt\, \docker-images.txt\, \docker-volumes.txt\, \docker-networks.txt\, \docker-contexts.txt\, \docker-buildx.txt\, \docker-version.txt\, \docker-info.txt\, \docker-compose-version.txt\, and \settings.json\ if present)

## 4) Optional tools
- **tailscale status:**
100.73.106.82   nietzsche2025        aaron@       windows -
100.81.233.44   ipad-pro-12-9-6th-gen-wificellular aaron@       iOS     offline
100.95.158.62   iphone-15-pro-max    aaron@       iOS     -
100.65.240.87   nietzsche-i9         aaron@       windows active; direct 10.0.0.48:41641, tx 393056 rx 267216
100.108.47.36   omni-alienware2025   aaron@       windows -

- **Aider in WSL:**
aider 0.86.1


## 5) Maps (current layout)
- **Repo tree:**  \docs/_machine_docs/NIETZSCHE2025/maps/repo-tree.txt\
- **n8n tree:**   \docs/_machine_docs/NIETZSCHE2025/maps/n8n-tree.txt\

> Both are ASCII trees truncated to 800 lines for readability.

---

*Generated by* \scripts/audit-machine.ps1\ *on* 2025-09-22 18:27:15 -07:00.
