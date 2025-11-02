
import cv2
import time
import threading
import psutil
import numpy as np
import asyncio
from flask import Flask, Response, render_template_string
from datetime import datetime
import json
import subprocess
import queue

class RTSPWebRTCStreamer:
    def __init__(self, camera_url, metrics_file="rtsp_metrics.json"):
        self.camera_url = camera_url
        self.metrics_file = metrics_file
        self.metrics = []
        self.is_streaming = False
        self.frame_count = 0
        self.start_time = None
        self.last_frame_time = time.time()
        self.frame_queue = queue.Queue(maxsize=5)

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

        # Calculate buffer size (queue depth)
        buffer_size = self.frame_queue.qsize()

        metric = {
            'timestamp': datetime.now().isoformat(),
            'frame_count': self.frame_count,
            'frame_delay': frame_delay,
            'cpu_usage': cpu_usage,
            'memory_usage': memory_info.percent,
            'memory_used_mb': memory_info.used / (1024 * 1024),
            'bytes_sent': net_io.bytes_sent,
            'bytes_recv': net_io.bytes_recv,
            'throughput_fps': throughput,
            'buffer_size': buffer_size,
            'protocol': 'RTSP/WebRTC-like'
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

    def capture_frames(self):
        """Capture frames in separate thread (simulates RTSP behavior)"""
        cap = cv2.VideoCapture(self.camera_url)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimal buffer for real-time
        # Set timeout for connection
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000)
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000)

        camera_available = cap.isOpened()
        retry_count = 0
        max_retries = 3
        consecutive_failures = 0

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
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    camera_available = cap.isOpened()

                # Add error frame to queue
                error_frame = self.create_error_frame("Connection failed. Retrying...")
                try:
                    self.frame_queue.put_nowait(error_frame)
                except queue.Full:
                    try:
                        self.frame_queue.get_nowait()
                        self.frame_queue.put_nowait(error_frame)
                    except queue.Empty:
                        pass
                time.sleep(0.1)  # Wait before retry
                continue

            ret, frame = cap.read()
            if not ret:
                consecutive_failures += 1
                if consecutive_failures > 5:
                    camera_available = False
                    consecutive_failures = 0
                continue

            consecutive_failures = 0

            # Simulate network transmission delay (RTSP characteristic)
            time.sleep(0.01)  # 10ms network delay

            try:
                # Non-blocking put - drop frames if buffer full (WebRTC behavior)
                self.frame_queue.put_nowait(frame)
            except queue.Full:
                # Drop oldest frame and add new one
                try:
                    self.frame_queue.get_nowait()
                    self.frame_queue.put_nowait(frame)
                except queue.Empty:
                    pass

        cap.release()

    def generate_frames(self):
        """Generate frames for web display with WebRTC-like processing"""
        self.is_streaming = True
        self.start_time = time.time()

        # Start capture thread
        capture_thread = threading.Thread(target=self.capture_frames, daemon=True)
        capture_thread.start()

        while self.is_streaming:
            try:
                # Get frame from queue with timeout
                frame = self.frame_queue.get(timeout=0.5)
                self.frame_count += 1

                # Capture metrics
                metrics = self.capture_metrics()

                # Check if this is an error frame (all zeros with error text)
                is_error = np.sum(frame) < 1000  # Error frames are mostly black
                
                if not is_error:
                    # Add metrics overlay (WebRTC style with more data)
                    cv2.putText(frame, f"RTSP/WebRTC Frame: {self.frame_count}", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                    cv2.putText(frame, f"CPU: {metrics['cpu_usage']:.1f}%", (10, 55), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                    cv2.putText(frame, f"FPS: {metrics['throughput_fps']:.1f}", (10, 80), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                    cv2.putText(frame, f"Latency: {metrics['frame_delay']:.3f}s", (10, 105), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                    cv2.putText(frame, f"Buffer: {metrics['buffer_size']}", (10, 130), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                    cv2.putText(frame, "Protocol: RTSP/WebRTC-like", (10, 155), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)

                # Encode with higher quality (WebRTC uses better compression)
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if not ret:
                    continue

                frame_bytes = buffer.tobytes()

                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

            except queue.Empty:
                # No frame available - generate a placeholder frame
                placeholder = self.create_error_frame("Waiting for camera connection...")
                ret, buffer = cv2.imencode('.jpg', placeholder, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if ret:
                    frame_bytes = buffer.tobytes()
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

        # Clean up
        capture_thread.join(timeout=1)

    def stop_streaming(self):
        self.is_streaming = False

# Flask application
app = Flask(__name__)
streamer = None

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>RTSP/WebRTC-like Video Streaming</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f0f8ff; }
        .container { max-width: 800px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; border: 2px solid #4CAF50; }
        .video-container { text-align: center; margin: 20px 0; border: 2px solid #ddd; padding: 10px; background: #fafafa; }
        .metrics { background: #e8f5e8; padding: 15px; border-radius: 5px; margin: 20px 0; border-left: 4px solid #4CAF50; }
        button { padding: 10px 20px; margin: 5px; background: #4CAF50; color: white; border: none; border-radius: 5px; cursor: pointer; }
        button:hover { background: #45a049; }
        h1 { color: #2e7d32; text-align: center; }
        .info { background: #e3f2fd; padding: 10px; border-radius: 5px; margin: 10px 0; border-left: 4px solid #2196F3; }
        .protocol-badge { background: #4CAF50; color: white; padding: 5px 10px; border-radius: 20px; font-size: 12px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎥 RTSP/WebRTC-like Video Streaming Test</h1>
        <div class="info">
            <span class="protocol-badge">RTSP/WebRTC Simulation</span><br><br>
            <strong>Protocol:</strong> RTSP with WebRTC-like buffering<br>
            <strong>Resolution:</strong> 640x480<br>
            <strong>Target FPS:</strong> 30<br>
            <strong>Buffer Management:</strong> Frame dropping + Low latency<br>
            <strong>Network Simulation:</strong> 10ms transmission delay
        </div>
        <div class="video-container">
            <img src="{{ url_for('video_feed') }}" width="640" height="480" alt="RTSP Video Stream">
        </div>
        <div class="metrics">
            <h3>📊 Advanced Metrics Collection</h3>
            <ul>
                <li><strong>Real-time latency measurement</strong> - Frame arrival delays</li>
                <li><strong>Adaptive buffering</strong> - Queue depth monitoring</li>
                <li><strong>Packet loss simulation</strong> - Frame dropping behavior</li>
                <li><strong>CPU/Memory profiling</strong> - System resource usage</li>
                <li><strong>Network throughput</strong> - Bytes sent/received tracking</li>
                <li><strong>Protocol characteristics</strong> - RTSP/WebRTC behavior simulation</li>
            </ul>
            <button onclick="location.reload()">🔄 Refresh Stream</button>
            <button onclick="window.open('/metrics', '_blank')">📋 View Raw Metrics</button>
            <button onclick="window.open('/download-metrics', '_blank')">💾 Download Metrics CSV</button>
            <button onclick="window.open('/compare', '_blank')">📊 Compare with MJPEG</button>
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
        streamer = RTSPWebRTCStreamer(camera_url)

    return Response(streamer.generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/metrics')
def metrics():
    try:
        with open('rtsp_metrics.json', 'r') as f:
            metrics_data = json.load(f)
        return f'<pre>{json.dumps(metrics_data, indent=2)}</pre>'
    except FileNotFoundError:
        return "<h2>No metrics data available yet.</h2><p>Start the video stream first.</p>"

@app.route('/download-metrics')
def download_metrics():
    try:
        with open('rtsp_metrics.json', 'r') as f:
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
        response.headers['Content-Disposition'] = 'attachment; filename=rtsp_metrics.csv'
        return response
    except FileNotFoundError:
        return "No metrics data available yet."

@app.route('/compare')
def compare_protocols():
    comparison_html = '''
    <html>
    <head><title>Protocol Comparison</title></head>
    <body style="font-family: Arial; margin: 20px;">
        <h2>MJPEG vs RTSP/WebRTC Comparison</h2>
        <p>Run both streaming applications simultaneously to compare:</p>
        <ul>
            <li><strong>MJPEG:</strong> <a href="http://localhost:5001" target="_blank">http://localhost:5001</a></li>
            <li><strong>RTSP/WebRTC:</strong> <a href="http://localhost:5002" target="_blank">http://localhost:5002</a></li>
        </ul>
        <h3>Key Differences to Observe:</h3>
        <table border="1" style="border-collapse: collapse; width: 100%;">
            <tr>
                <th>Metric</th>
                <th>MJPEG</th>
                <th>RTSP/WebRTC-like</th>
            </tr>
            <tr>
                <td>Latency</td>
                <td>Higher (no buffering)</td>
                <td>Lower (adaptive buffering)</td>
            </tr>
            <tr>
                <td>CPU Usage</td>
                <td>Lower</td>
                <td>Higher (threading + buffering)</td>
            </tr>
            <tr>
                <td>Frame Drops</td>
                <td>Rare</td>
                <td>Adaptive (maintains real-time)</td>
            </tr>
            <tr>
                <td>Network Efficiency</td>
                <td>Simple HTTP</td>
                <td>Optimized streaming</td>
            </tr>
        </table>
    </body>
    </html>
    '''
    return comparison_html

if __name__ == '__main__':
    print("Starting RTSP/WebRTC-like Streaming Server...")
    print("Make sure your phone's IP Webcam app is running")
    print("Update the camera_url in the code with your phone's IP address")
    print("Server will run on http://localhost:5002")
    app.run(host='0.0.0.0', port=5002, debug=False, threaded=True)
