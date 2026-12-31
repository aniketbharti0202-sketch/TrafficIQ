# TrafficIQ 🚦
### AI-Powered Real-Time Vehicle Detection, Tracking & Traffic Analytics Platform

TrafficIQ is an intelligent traffic monitoring and analytics platform built using **YOLO26, OpenCV, Python and Django**. It detects, tracks, counts and analyzes vehicles from uploaded traffic videos and generates meaningful traffic insights through an interactive web dashboard.

The platform provides vehicle counting, direction-wise analytics, lane-wise statistics, approximate vehicle speed measurement, congestion monitoring and stopped-vehicle detection.

## 🚀 Key Features

- **AI Vehicle Detection:** Detects cars, motorcycles, buses and trucks using YOLO.
- **Vehicle Tracking:** Tracks detected vehicles across video frames.
- **Direction-Wise Counting:** Counts vehicles moving in upward and downward directions.
- **Lane-Wise Analytics:** Provides separate vehicle statistics for each configured lane.
- **Speed Estimation:** Estimates vehicle speed in km/h using camera calibration.
- **Congestion Detection:** Analyzes traffic density and estimates LOW, MODERATE, HIGH and SEVERE traffic conditions.
- **Stopped Vehicle Detection:** Identifies stationary vehicles and vehicles waiting in traffic queues.
- **Interactive Dashboard:** Displays traffic statistics and visual analytics.
- **Background Processing:** Processes uploaded videos without blocking the website.
- **Progress Monitoring:** Displays processing progress, frame count and FPS.
- **Report Generation:** Downloads PDF reports and Excel workbooks.
- **Data Export:** Provides CSV, JSON and log files.
- **User Authentication:** Login, registration and user-specific job history.
- **Admin Dashboard:** Job monitoring, user management and system statistics.

## 📸 Project Screenshots

### 1. Main Dashboard
![TrafficIQ Main Dashboard](screenshots/dashboard-main.png)

### 2. Traffic Analytics Dashboard
![TrafficIQ Analytics Dashboard](screenshots/dashboard-stats.png)

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| AI / Object Detection | YOLO26, Ultralytics |
| Computer Vision | OpenCV |
| Deep Learning | PyTorch |
| Backend | Django |
| Frontend | HTML, CSS, JavaScript, Bootstrap |
| Object Tracking | ByteTrack |
| Database | SQLite |
| Data Processing | NumPy, Pandas |
| Reports | ReportLab, OpenPyXL |
| Testing | Python unittest, Django TestCase |
| Development Environment | VS Code |

## 🏗️ System Architecture

1. User logs into the TrafficIQ web application.
2. User uploads a traffic video and configures analysis options.
3. Django creates a processing job.
4. The YOLO-based counter processes the video in the background.
5. OpenCV handles video frames, vehicle tracking and analytics.
6. Traffic statistics and generated output files are saved.
7. The dashboard displays the results.
8. Users can download the processed video and reports.

## 📂 Project Structure

```text
TrafficIQ/
│
├── webapp/                  # Django project configuration
├── traffic/                 # Main Django application
│   ├── templates/            # HTML templates
│   ├── migrations/           # Database migrations
│   ├── models.py             # Database models
│   ├── views.py              # Application views
│   ├── services.py           # Background processing
│   ├── forms.py              # Upload forms
│   ├── admin.py              # Django admin configuration
│   └── tests.py              # Django application tests
│
├── tests/                   # Core vehicle counter tests
├── videos/                  # Input videos
├── lane_configs/            # Lane configurations
├── media/                   # Uploaded media
├── outputs/                 # Generated processing results
│
├── traffic_counter.py       # Main YOLO vehicle counter
├── lanes.py                 # Lane detection logic
├── lane_setup.py            # Lane configuration tool
├── speed.py                 # Speed estimation
├── calibrate.py             # Camera calibration
├── congestion.py            # Congestion analysis
├── measure_speed.py         # Reference speed measurement
├── check_accuracy.py        # Counting accuracy evaluation
├── check_speed.py           # Speed evaluation
├── trim_video.py            # Video trimming utility
│
├── manage.py
├── requirements.txt
├── README.md
└── .gitignore
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```powershell
git clone https://github.com/aniketbharti0202-sketch/TrafficIQ.git
cd TrafficIQ
```

### 2. Create a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For NVIDIA GPU acceleration, install a compatible CUDA-enabled PyTorch build from the official PyTorch installation guide:

https://pytorch.org/get-started/locally/

Check GPU availability:

```powershell
python check_gpu.py
```

### 4. Configure environment variables

Generate a Django secret key:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Set the generated key in PowerShell:

```powershell
$env:TRAFFIQ_SECRET_KEY = "YOUR_GENERATED_SECRET_KEY"
```

For persistent configuration, save it in your Windows user environment variables.

Do not commit secret keys to GitHub.

### 5. Initialize the database

```powershell
python manage.py migrate
```

Create an administrator account:

```powershell
python manage.py createsuperuser
```

### 6. Run the application

```powershell
python manage.py runserver
```

Open the application:

http://127.0.0.1:8000/

## 📊 Traffic Analytics

TrafficIQ provides multiple levels of traffic analysis:

**Vehicle Counting**
- Total vehicle count
- Vehicle-type distribution
- Upward and downward movement

**Lane Analytics**
- Vehicle count per lane
- Direction-wise lane statistics
- Traffic distribution percentages

**Speed Monitoring**
- Approximate vehicle speed in km/h
- Speed-limit monitoring
- Per-vehicle speed statistics

**Congestion Monitoring**
- LOW
- MODERATE
- HIGH
- SEVERE

**Stopped Vehicle Monitoring**
- Queue vehicles
- Stationary vehicles requiring attention

*Note: Speed measurements are approximate and depend on camera calibration. Congestion thresholds should be configured for the particular camera and road.*

## 📁 Generated Outputs

Depending on the processing options, TrafficIQ can generate:

| Output | Description |
|---|---|
| result.mp4 | Processed video with detection and tracking |
| events.csv | Vehicle counting events |
| summary.json | Overall traffic summary |
| speeds.csv | Vehicle speed statistics |
| congestion.csv | Congestion analysis |
| stopped.csv | Stopped vehicle information |
| log.txt | Processing logs |
| PDF Report | Downloadable traffic report |
| Excel Report | Multi-sheet traffic analytics workbook |

## 🧪 Testing

TrafficIQ includes automated tests for both the Django application and the core vehicle analytics engine.

Run core counter tests:

```powershell
python -m unittest discover -s tests -v
```

Run Django application tests:

```powershell
python manage.py test traffic
```

Check Django configuration:

```powershell
python manage.py check
```

**Current test results:**
- Core counter tests: 32 passed
- Django application tests: 6 passed
- Total: 38 passed, 0 failed

The core tests use simulated models and generated videos, so actual YOLO inference and GPU hardware are not required for those tests.

## 🔮 Future Improvements

- Real-time CCTV camera integration
- Live traffic monitoring
- Advanced traffic prediction
- Multi-camera traffic analytics
- Cloud deployment
- Automated traffic violation detection
- Real-time traffic alerts

## 👨‍💻 Author

**Aniket Bharti**

B.Tech – Computer Science and Engineering

GitHub: https://github.com/aniketbharti0202-sketch

## 📜 License

This project uses Ultralytics YOLO. Review the applicable Ultralytics licensing terms before commercial deployment:

https://www.ultralytics.com/license

This repository is intended for educational and portfolio purposes.

## ?? Project Demo

Watch the complete TrafficIQ demonstration:

[? Watch TrafficIQ Demo Video](demo/trafficiq-demo.mp4)
