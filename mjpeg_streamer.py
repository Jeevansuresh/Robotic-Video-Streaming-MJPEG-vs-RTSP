
import cv2
import time
import threading
import psutil
import numpy as np
from flask import Flask, Response, render_template_string
from datetime import datetime
import json

class MJPEGStreamer:
    def __init__(self, camera_url, metrics_file="mjpeg_metrics.json"):
        self.camera_url = camera_url
        self.metrics_file = metrics_file
        self.metrics = []
        self.is_streaming = False
        self.frame_count = 0
        self.start_time = None
        self.last_frame_time = time.time()

    def capture_metrics(self):
        """Capture performance metrics"""
        current_time = time.time()
        cpu_usage = psutil.cpu_percent(interval=0.1)
        memory_info = psutil.virtual_memory()
        net_io = psutil.net_io_counters()

        # Calculate frame delay
        frame_delay = current_time - self.last_frame_time
        self.last_frame_time = current_time

        # Calculate throughput
        if self.start_time:
            elapsed_time = current_time - self.start_time
            throughput = self.frame_count / elapsed_time if elapsed_time > 0 else 0
        else:
            throughput = 0

        metric = {
            'timestamp': datetime.now().isoformat(),
            'frame_count': self.frame_count,
            'frame_delay': frame_delay,
            'cpu_usage': cpu_usage,
            'memory_usage': memory_info.percent,
            'memory_used_mb': memory_info.used / (1024 * 1024),
            'bytes_sent': net_io.bytes_sent,
            'bytes_recv': net_io.bytes_recv,
            'throughput_fps': throughput
        }

        self.metrics.append(metric)

        # Save metrics to file every 10 frames
        if self.frame_count % 10 == 0:
            with open(self.metrics_file, 'w') as f:
                json.dump(self.metrics, f, indent=2)

        return metric

    def create_error_frame(self, message):
        """Create an error frame to display when camera is unavailable"""
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(frame, "Camera Unavailable", (120, 200), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        cv2.putText(frame, message, (50, 240), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Camera URL: {self.camera_url}", (50, 280), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
        return frame

    def generate_frames(self):
        """Generate MJPEG frames from camera"""
        cap = cv2.VideoCapture(self.camera_url)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        # Set timeout for connection
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000)
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000)

        camera_available = cap.isOpened()
        retry_count = 0
        max_retries = 3

        self.is_streaming = True
        self.start_time = time.time()

        while self.is_streaming:
            if not camera_available:
                # Try to reconnect periodically
                retry_count += 1
                if retry_count > max_retries:
                    retry_count = 0
                    cap.release()
                    cap = cv2.VideoCapture(self.camera_url)
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    cap.set(cv2.CAP_PROP_FPS, 30)
                    camera_available = cap.isOpened()

                # Generate error frame
                frame = self.create_error_frame("Connection failed. Retrying...")
                self.frame_count += 1
                metrics = self.capture_metrics()
                
                # Add retry info
                cv2.putText(frame, f"Retry: {retry_count}/{max_retries}", (10, 320), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 165, 255), 2)
            else:
                ret, frame = cap.read()
                if not ret:
                    camera_available = False
                    frame = self.create_error_frame("Frame read failed")
                else:
                    self.frame_count += 1
                    metrics = self.capture_metrics()

                    # Add metrics overlay to frame
                    cv2.putText(frame, f"Frame: {self.frame_count}", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    cv2.putText(frame, f"CPU: {metrics['cpu_usage']:.1f}%", (10, 60), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    cv2.putText(frame, f"FPS: {metrics['throughput_fps']:.1f}", (10, 90), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    cv2.putText(frame, f"Delay: {metrics['frame_delay']:.3f}s", (10, 120), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            # Encode frame as JPEG
            ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if not ret:
                continue

            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

            time.sleep(0.033)  # ~30 FPS

        cap.release()

    def stop_streaming(self):
        self.is_streaming = False

# Flask application
app = Flask(__name__)
streamer = None

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>MJPEG Video Streaming</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
        .container { max-width: 800px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; }
        .video-container { text-align: center; margin: 20px 0; border: 2px solid #ddd; padding: 10px; }
        .metrics { background: #f0f0f0; padding: 15px; border-radius: 5px; margin: 20px 0; }
        button { padding: 10px 20px; margin: 5px; background: #007bff; color: white; border: none; border-radius: 5px; cursor: pointer; }
        button:hover { background: #0056b3; }
        h1 { color: #333; text-align: center; }
        .info { background: #e7f3ff; padding: 10px; border-radius: 5px; margin: 10px 0; }
    </style>
</head>
<body>
    <div class="container">
        <h1>MJPEG Video Streaming Test</h1>
        <div class="info">
            <strong>Protocol:</strong> Motion JPEG over HTTP<br>
            <strong>Resolution:</strong> 640x480<br>
            <strong>Target FPS:</strong> 30
        </div>
        <div class="video-container">
            <img src="{{ url_for('video_feed') }}" width="640" height="480" alt="Video Stream">
        </div>
        <div class="metrics">
            <h3>Real-time Metrics Display</h3>
            <ul>
                <li>Frame counter and FPS are overlaid on video</li>
                <li>CPU usage percentage</li>
                <li>Frame arrival delay</li>
                <li>Detailed metrics saved to mjpeg_metrics.json</li>
            </ul>
            <button onclick="location.reload()">Refresh Stream</button>
            <button onclick="window.open('/metrics', '_blank')">View Raw Metrics</button>
            <button onclick="window.open('/download-metrics', '_blank')">Download Metrics CSV</button>
        </div>
    </div>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/video_feed')
def video_feed():
    global streamer
    if not streamer:
        # Replace with your IP camera URL or use 0 for webcam
        camera_url = "http://192.168.1.9:4747/video"  # IP Webcam app URL
        streamer = MJPEGStreamer(camera_url)

    return Response(streamer.generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/metrics')
def metrics():
    try:
        with open('mjpeg_metrics.json', 'r') as f:
            metrics_data = json.load(f)
        return f'<pre>{json.dumps(metrics_data, indent=2)}</pre>'
    except FileNotFoundError:
        return "<h2>No metrics data available yet.</h2><p>Start the video stream first.</p>"

@app.route('/download-metrics')
def download_metrics():
    try:
        with open('mjpeg_metrics.json', 'r') as f:
            metrics_data = json.load(f)

        # Convert to CSV format
        import csv
        import io
        output = io.StringIO()

        if metrics_data:
            fieldnames = metrics_data[0].keys()
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(metrics_data)

        response = Response(output.getvalue(), mimetype='text/csv')
        response.headers['Content-Disposition'] = 'attachment; filename=mjpeg_metrics.csv'
        return response
    except FileNotFoundError:
        return "No metrics data available yet."

if __name__ == '__main__':
    print("Starting MJPEG Streaming Server...")
    print("Make sure your phone's IP Webcam app is running")
    print("Update the camera_url in the code with your phone's IP address")
    print("Server will run on http://localhost:5001")
    app.run(host='0.0.0.0', port=5001, debug=False, threaded=True)
