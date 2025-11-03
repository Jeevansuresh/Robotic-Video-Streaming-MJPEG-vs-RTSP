# Streaming Project

This project evaluates the performance of RTSP and MJPEG streaming protocols in real-time applications such as robotics, video conferencing, and surveillance. Metrics including frame rate (FPS), latency, CPU and Memory utilization, and Throughput FPS were analyze. Based on the findings, an adaptive switching model was proposed that dynamically selects between RTSP and MJPEG depending on available system resources and network bandwidth, ensuring optimal streaming efficiency and stability.

The Github Repo provides a comparison and dashboard for video streaming using MJPEG and RTSP protocols, with real-time metrics and performance monitoring.
## Main Python Scripts

- **mjpeg_streamer.py**: Streams MJPEG video from an IP camera or webcam, overlays real-time metrics, and serves a web dashboard via Flask.
- **rtsp_webrtc_streamer.py**: Streams RTSP video and provides similar metrics and dashboard functionality (update camera URL as needed).
- **streaming_stats_dashboard.py**: Visualizes and compares streaming performance metrics from MJPEG and RTSP logs.

## Features
- Real-time video streaming via MJPEG and RTSP
- Metrics overlay: frame count, FPS, CPU usage, frame delay
- Metrics saved to JSON and downloadable as CSV
- Web dashboard for live viewing and metrics
- Performance comparison and visualization

## Requirements
Install dependencies using pip:

```powershell
pip install -r requirements.txt
```

### requirements.txt
```
Flask==2.3.3
Werkzeug==2.3.7
opencv-python>=4.10.0
numpy>=2.1.0
psutil==5.9.6
pandas==2.0.3
matplotlib==3.7.2
Jinja2==3.1.2
MarkupSafe==2.1.3
```

## Usage

### MJPEG Streaming
Run the MJPEG streamer:
```powershell
python mjpeg_streamer.py
```
- Open your browser at [http://localhost:5001](http://localhost:5001)
- Update the `camera_url` in the script for your IP camera or use `0` for webcam

### RTSP Streaming
Run the RTSP streamer:
```powershell
python rtsp_webrtc_streamer.py
```
- Update the `camera_url` in the script for your RTSP source

### Dashboard
Run the dashboard:
```powershell
python streaming_stats_dashboard.py
```
- Visualizes metrics from `mjpeg_metrics.json` and `rtsp_metrics.json`

## Notes
- Make sure your camera source is running and accessible
- Metrics are saved every 10 frames
- Download metrics as CSV from the web dashboard

## License
MIT License
