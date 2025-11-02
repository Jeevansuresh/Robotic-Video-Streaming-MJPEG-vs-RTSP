
import json
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Use non-GUI backend to avoid threading issues on macOS
import matplotlib.pyplot as plt
import numpy as np
from flask import Flask, render_template_string, request, Response
import time
from datetime import datetime
import io
import base64

class StreamingMetricsAnalyzer:
    def __init__(self):
        self.mjpeg_data = None
        self.rtsp_data = None

    def load_data(self):
        """Load metrics data from both streaming protocols"""
        try:
            with open('mjpeg_metrics.json', 'r') as f:
                self.mjpeg_data = json.load(f)
            print(f"Loaded {len(self.mjpeg_data)} MJPEG metrics")
        except FileNotFoundError:
            print("MJPEG metrics file not found")
            self.mjpeg_data = []

        try:
            with open('rtsp_metrics.json', 'r') as f:
                self.rtsp_data = json.load(f)
            print(f"Loaded {len(self.rtsp_data)} RTSP metrics")
        except FileNotFoundError:
            print("RTSP metrics file not found")
            self.rtsp_data = []

    def analyze_latency(self):
        """Analyze frame arrival delays"""
        analysis = {
            'mjpeg': {'avg_latency': 0, 'max_latency': 0, 'min_latency': 0, 'std_latency': 0},
            'rtsp': {'avg_latency': 0, 'max_latency': 0, 'min_latency': 0, 'std_latency': 0}
        }

        if self.mjpeg_data:
            delays = [item['frame_delay'] for item in self.mjpeg_data if 'frame_delay' in item]
            if delays:
                analysis['mjpeg'] = {
                    'avg_latency': np.mean(delays),
                    'max_latency': np.max(delays),
                    'min_latency': np.min(delays),
                    'std_latency': np.std(delays)
                }

        if self.rtsp_data:
            delays = [item['frame_delay'] for item in self.rtsp_data if 'frame_delay' in item]
            if delays:
                analysis['rtsp'] = {
                    'avg_latency': np.mean(delays),
                    'max_latency': np.max(delays),
                    'min_latency': np.min(delays),
                    'std_latency': np.std(delays)
                }

        return analysis

    def analyze_throughput(self):
        """Analyze throughput and frame rates"""
        analysis = {
            'mjpeg': {'avg_fps': 0, 'max_fps': 0, 'total_frames': 0},
            'rtsp': {'avg_fps': 0, 'max_fps': 0, 'total_frames': 0}
        }

        if self.mjpeg_data:
            fps_values = [item['throughput_fps'] for item in self.mjpeg_data if 'throughput_fps' in item and item['throughput_fps'] > 0]
            if fps_values:
                analysis['mjpeg'] = {
                    'avg_fps': np.mean(fps_values),
                    'max_fps': np.max(fps_values),
                    'total_frames': len(self.mjpeg_data)
                }

        if self.rtsp_data:
            fps_values = [item['throughput_fps'] for item in self.rtsp_data if 'throughput_fps' in item and item['throughput_fps'] > 0]
            if fps_values:
                analysis['rtsp'] = {
                    'avg_fps': np.mean(fps_values),
                    'max_fps': np.max(fps_values),
                    'total_frames': len(self.rtsp_data)
                }

        return analysis

    def analyze_resource_usage(self):
        """Analyze CPU and memory usage"""
        analysis = {
            'mjpeg': {'avg_cpu': 0, 'max_cpu': 0, 'avg_memory': 0, 'max_memory': 0},
            'rtsp': {'avg_cpu': 0, 'max_cpu': 0, 'avg_memory': 0, 'max_memory': 0}
        }

        if self.mjpeg_data:
            cpu_values = [item['cpu_usage'] for item in self.mjpeg_data if 'cpu_usage' in item]
            memory_values = [item['memory_usage'] for item in self.mjpeg_data if 'memory_usage' in item]

            if cpu_values and memory_values:
                analysis['mjpeg'] = {
                    'avg_cpu': np.mean(cpu_values),
                    'max_cpu': np.max(cpu_values),
                    'avg_memory': np.mean(memory_values),
                    'max_memory': np.max(memory_values)
                }

        if self.rtsp_data:
            cpu_values = [item['cpu_usage'] for item in self.rtsp_data if 'cpu_usage' in item]
            memory_values = [item['memory_usage'] for item in self.rtsp_data if 'memory_usage' in item]

            if cpu_values and memory_values:
                analysis['rtsp'] = {
                    'avg_cpu': np.mean(cpu_values),
                    'max_cpu': np.max(cpu_values),
                    'avg_memory': np.mean(memory_values),
                    'max_memory': np.max(memory_values)
                }

        return analysis

    def generate_plots(self):
        """Generate comparison plots"""
        plots = {}

        # Create figure with subplots
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('Video Streaming Protocol Comparison', fontsize=16, fontweight='bold')

        # Plot 1: Frame Delay Over Time
        if self.mjpeg_data:
            mjpeg_delays = [item['frame_delay'] for item in self.mjpeg_data if 'frame_delay' in item]
            ax1.plot(range(len(mjpeg_delays)), mjpeg_delays, label='MJPEG', color='blue', alpha=0.7)

        if self.rtsp_data:
            rtsp_delays = [item['frame_delay'] for item in self.rtsp_data if 'frame_delay' in item]
            ax1.plot(range(len(rtsp_delays)), rtsp_delays, label='RTSP/WebRTC', color='red', alpha=0.7)

        ax1.set_title('Frame Arrival Delay vs Time')
        ax1.set_xlabel('Frame Number')
        ax1.set_ylabel('Delay (seconds)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)

        # Plot 2: CPU Usage Over Time
        if self.mjpeg_data:
            mjpeg_cpu = [item['cpu_usage'] for item in self.mjpeg_data if 'cpu_usage' in item]
            ax2.plot(range(len(mjpeg_cpu)), mjpeg_cpu, label='MJPEG', color='blue', alpha=0.7)

        if self.rtsp_data:
            rtsp_cpu = [item['cpu_usage'] for item in self.rtsp_data if 'cpu_usage' in item]
            ax2.plot(range(len(rtsp_cpu)), rtsp_cpu, label='RTSP/WebRTC', color='red', alpha=0.7)

        ax2.set_title('CPU Usage vs Time')
        ax2.set_xlabel('Sample Number')
        ax2.set_ylabel('CPU Usage (%)')
        ax2.legend()
        ax2.grid(True, alpha=0.3)

        # Plot 3: Throughput Comparison
        throughput_data = self.analyze_throughput()
        protocols = ['MJPEG', 'RTSP/WebRTC']
        avg_fps = [throughput_data['mjpeg']['avg_fps'], throughput_data['rtsp']['avg_fps']]

        bars = ax3.bar(protocols, avg_fps, color=['blue', 'red'], alpha=0.7)
        ax3.set_title('Average Throughput Comparison')
        ax3.set_ylabel('Average FPS')

        # Add value labels on bars
        for bar, fps in zip(bars, avg_fps):
            height = bar.get_height()
            ax3.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                    f'{fps:.1f}', ha='center', va='bottom')

        # Plot 4: Latency Distribution
        latency_data = self.analyze_latency()

        if self.mjpeg_data and self.rtsp_data:
            mjpeg_delays = [item['frame_delay'] for item in self.mjpeg_data if 'frame_delay' in item]
            rtsp_delays = [item['frame_delay'] for item in self.rtsp_data if 'frame_delay' in item]

            ax4.hist(mjpeg_delays, bins=20, alpha=0.7, label='MJPEG', color='blue')
            ax4.hist(rtsp_delays, bins=20, alpha=0.7, label='RTSP/WebRTC', color='red')
            ax4.set_title('Latency Distribution')
            ax4.set_xlabel('Frame Delay (seconds)')
            ax4.set_ylabel('Frequency')
            ax4.legend()
            ax4.grid(True, alpha=0.3)

        plt.tight_layout()

        # Convert plot to base64 string
        img_buffer = io.BytesIO()
        plt.savefig(img_buffer, format='png', dpi=150, bbox_inches='tight')
        img_buffer.seek(0)
        plot_data = base64.b64encode(img_buffer.getvalue()).decode()
        plt.close()

        return plot_data

    def generate_report(self):
        """Generate comprehensive analysis report"""
        self.load_data()

        latency_analysis = self.analyze_latency()
        throughput_analysis = self.analyze_throughput()
        resource_analysis = self.analyze_resource_usage()

        report = {
            'timestamp': datetime.now().isoformat(),
            'data_availability': {
                'mjpeg_samples': len(self.mjpeg_data) if self.mjpeg_data else 0,
                'rtsp_samples': len(self.rtsp_data) if self.rtsp_data else 0
            },
            'latency_analysis': latency_analysis,
            'throughput_analysis': throughput_analysis,
            'resource_analysis': resource_analysis,
            'plot_data': self.generate_plots()
        }

        return report

# Flask application for statistics dashboard
app = Flask(__name__)
analyzer = StreamingMetricsAnalyzer()

@app.route('/')
def dashboard():
    report = analyzer.generate_report()

    dashboard_html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Video Streaming Performance Dashboard</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
            .container { max-width: 1200px; margin: 0 auto; }
            .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                     color: white; padding: 20px; border-radius: 10px; text-align: center; margin-bottom: 20px; }
            .metrics-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin: 20px 0; }
            .metric-card { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
            .metric-card h3 { margin-top: 0; color: #333; border-bottom: 2px solid #eee; padding-bottom: 10px; }
            .comparison-table { width: 100%; border-collapse: collapse; margin: 10px 0; }
            .comparison-table th, .comparison-table td { padding: 8px; text-align: left; border-bottom: 1px solid #ddd; }
            .comparison-table th { background-color: #f8f9fa; font-weight: bold; }
            .plot-container { text-align: center; margin: 20px 0; }
            .plot-container img { max-width: 100%; border: 1px solid #ddd; border-radius: 5px; }
            .status { padding: 10px; border-radius: 5px; margin: 10px 0; }
            .status.success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
            .status.warning { background: #fff3cd; color: #856404; border: 1px solid #ffeaa7; }
            .refresh-btn { background: #28a745; color: white; padding: 10px 20px; border: none; 
                          border-radius: 5px; cursor: pointer; margin: 10px 5px; }
            .refresh-btn:hover { background: #218838; }
        </style>
        <script>
            function autoRefresh() {
                setTimeout(function() {
                    location.reload();
                }, 5000); // Refresh every 5 seconds
            }
            // autoRefresh(); // Uncomment for auto-refresh
        </script>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>📊 Video Streaming Performance Dashboard</h1>
                <p>Real-time analysis of MJPEG vs RTSP/WebRTC streaming protocols</p>
                <p>Last updated: {{ report.timestamp }}</p>
            </div>

            {% if report.data_availability.mjpeg_samples == 0 and report.data_availability.rtsp_samples == 0 %}
            <div class="status warning">
                <strong>⚠️ No Data Available</strong><br>
                Start the streaming applications to collect performance metrics:<br>
                • MJPEG: <code>python mjpeg_streamer.py</code><br>
                • RTSP/WebRTC: <code>python rtsp_webrtc_streamer.py</code>
            </div>
            {% else %}
            <div class="status success">
                <strong>✅ Data Available</strong><br>
                MJPEG samples: {{ report.data_availability.mjpeg_samples }} | 
                RTSP samples: {{ report.data_availability.rtsp_samples }}
            </div>
            {% endif %}

            <button class="refresh-btn" onclick="location.reload()">🔄 Refresh Data</button>
            <button class="refresh-btn" onclick="window.open('/download-report', '_blank')">💾 Download Report</button>

            <div class="metrics-grid">
                <div class="metric-card">
                    <h3>📈 Latency Analysis</h3>
                    <table class="comparison-table">
                        <tr><th>Metric</th><th>MJPEG</th><th>RTSP/WebRTC</th></tr>
                        <tr><td>Average Latency</td>
                            <td>{{ "%.3f"|format(report.latency_analysis.mjpeg.avg_latency) }}s</td>
                            <td>{{ "%.3f"|format(report.latency_analysis.rtsp.avg_latency) }}s</td></tr>
                        <tr><td>Max Latency</td>
                            <td>{{ "%.3f"|format(report.latency_analysis.mjpeg.max_latency) }}s</td>
                            <td>{{ "%.3f"|format(report.latency_analysis.rtsp.max_latency) }}s</td></tr>
                        <tr><td>Std Deviation</td>
                            <td>{{ "%.3f"|format(report.latency_analysis.mjpeg.std_latency) }}s</td>
                            <td>{{ "%.3f"|format(report.latency_analysis.rtsp.std_latency) }}s</td></tr>
                    </table>
                </div>

                <div class="metric-card">
                    <h3>🚀 Throughput Analysis</h3>
                    <table class="comparison-table">
                        <tr><th>Metric</th><th>MJPEG</th><th>RTSP/WebRTC</th></tr>
                        <tr><td>Average FPS</td>
                            <td>{{ "%.1f"|format(report.throughput_analysis.mjpeg.avg_fps) }}</td>
                            <td>{{ "%.1f"|format(report.throughput_analysis.rtsp.avg_fps) }}</td></tr>
                        <tr><td>Max FPS</td>
                            <td>{{ "%.1f"|format(report.throughput_analysis.mjpeg.max_fps) }}</td>
                            <td>{{ "%.1f"|format(report.throughput_analysis.rtsp.max_fps) }}</td></tr>
                        <tr><td>Total Frames</td>
                            <td>{{ report.throughput_analysis.mjpeg.total_frames }}</td>
                            <td>{{ report.throughput_analysis.rtsp.total_frames }}</td></tr>
                    </table>
                </div>

                <div class="metric-card">
                    <h3>💻 Resource Usage Analysis</h3>
                    <table class="comparison-table">
                        <tr><th>Metric</th><th>MJPEG</th><th>RTSP/WebRTC</th></tr>
                        <tr><td>Average CPU %</td>
                            <td>{{ "%.1f"|format(report.resource_analysis.mjpeg.avg_cpu) }}%</td>
                            <td>{{ "%.1f"|format(report.resource_analysis.rtsp.avg_cpu) }}%</td></tr>
                        <tr><td>Max CPU %</td>
                            <td>{{ "%.1f"|format(report.resource_analysis.mjpeg.max_cpu) }}%</td>
                            <td>{{ "%.1f"|format(report.resource_analysis.rtsp.max_cpu) }}%</td></tr>
                        <tr><td>Average Memory %</td>
                            <td>{{ "%.1f"|format(report.resource_analysis.mjpeg.avg_memory) }}%</td>
                            <td>{{ "%.1f"|format(report.resource_analysis.rtsp.avg_memory) }}%</td></tr>
                    </table>
                </div>

                <div class="metric-card">
                    <h3>🏆 Performance Summary</h3>
                    <div style="padding: 10px; background: #f8f9fa; border-radius: 5px; margin: 10px 0;">
                        {% set mjpeg_latency = report.latency_analysis.mjpeg.avg_latency %}
                        {% set rtsp_latency = report.latency_analysis.rtsp.avg_latency %}
                        {% if mjpeg_latency > 0 and rtsp_latency > 0 %}
                            {% if mjpeg_latency < rtsp_latency %}
                                <p><strong>🏅 Lower Latency:</strong> MJPEG ({{ "%.3f"|format(mjpeg_latency) }}s vs {{ "%.3f"|format(rtsp_latency) }}s)</p>
                            {% else %}
                                <p><strong>🏅 Lower Latency:</strong> RTSP/WebRTC ({{ "%.3f"|format(rtsp_latency) }}s vs {{ "%.3f"|format(mjpeg_latency) }}s)</p>
                            {% endif %}
                        {% endif %}

                        {% set mjpeg_fps = report.throughput_analysis.mjpeg.avg_fps %}
                        {% set rtsp_fps = report.throughput_analysis.rtsp.avg_fps %}
                        {% if mjpeg_fps > 0 and rtsp_fps > 0 %}
                            {% if mjpeg_fps > rtsp_fps %}
                                <p><strong>🏅 Higher Throughput:</strong> MJPEG ({{ "%.1f"|format(mjpeg_fps) }} vs {{ "%.1f"|format(rtsp_fps) }} FPS)</p>
                            {% else %}
                                <p><strong>🏅 Higher Throughput:</strong> RTSP/WebRTC ({{ "%.1f"|format(rtsp_fps) }} vs {{ "%.1f"|format(mjpeg_fps) }} FPS)</p>
                            {% endif %}
                        {% endif %}

                        {% set mjpeg_cpu = report.resource_analysis.mjpeg.avg_cpu %}
                        {% set rtsp_cpu = report.resource_analysis.rtsp.avg_cpu %}
                        {% if mjpeg_cpu > 0 and rtsp_cpu > 0 %}
                            {% if mjpeg_cpu < rtsp_cpu %}
                                <p><strong>🏅 Lower CPU Usage:</strong> MJPEG ({{ "%.1f"|format(mjpeg_cpu) }}% vs {{ "%.1f"|format(rtsp_cpu) }}%)</p>
                            {% else %}
                                <p><strong>🏅 Lower CPU Usage:</strong> RTSP/WebRTC ({{ "%.1f"|format(rtsp_cpu) }}% vs {{ "%.1f"|format(mjpeg_cpu) }}%)</p>
                            {% endif %}
                        {% endif %}
                    </div>
                </div>
            </div>

            {% if report.plot_data %}
            <div class="plot-container">
                <h3>📊 Performance Visualization</h3>
                <img src="data:image/png;base64,{{ report.plot_data }}" alt="Performance Comparison Plots">
            </div>
            {% endif %}
        </div>
    </body>
    </html>
    '''

    return render_template_string(dashboard_html, report=report)

@app.route('/download-report')
def download_report():
    report = analyzer.generate_report()

    # Create detailed CSV report
    csv_data = []

    # Add summary row
    csv_data.append(['Metric Category', 'Protocol', 'Value', 'Unit'])

    # Latency data
    lat = report['latency_analysis']
    csv_data.extend([
        ['Latency', 'MJPEG Avg', lat['mjpeg']['avg_latency'], 'seconds'],
        ['Latency', 'MJPEG Max', lat['mjpeg']['max_latency'], 'seconds'],
        ['Latency', 'RTSP Avg', lat['rtsp']['avg_latency'], 'seconds'],
        ['Latency', 'RTSP Max', lat['rtsp']['max_latency'], 'seconds'],
    ])

    # Throughput data
    tput = report['throughput_analysis']
    csv_data.extend([
        ['Throughput', 'MJPEG Avg FPS', tput['mjpeg']['avg_fps'], 'frames/sec'],
        ['Throughput', 'MJPEG Total Frames', tput['mjpeg']['total_frames'], 'frames'],
        ['Throughput', 'RTSP Avg FPS', tput['rtsp']['avg_fps'], 'frames/sec'],
        ['Throughput', 'RTSP Total Frames', tput['rtsp']['total_frames'], 'frames'],
    ])

    # Resource data
    res = report['resource_analysis']
    csv_data.extend([
        ['Resource Usage', 'MJPEG Avg CPU', res['mjpeg']['avg_cpu'], 'percent'],
        ['Resource Usage', 'MJPEG Avg Memory', res['mjpeg']['avg_memory'], 'percent'],
        ['Resource Usage', 'RTSP Avg CPU', res['rtsp']['avg_cpu'], 'percent'],
        ['Resource Usage', 'RTSP Avg Memory', res['rtsp']['avg_memory'], 'percent'],
    ])

    # Convert to CSV string
    import csv
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerows(csv_data)

    response = Response(output.getvalue(), mimetype='text/csv')
    response.headers['Content-Disposition'] = 'attachment; filename=streaming_performance_report.csv'
    return response

if __name__ == '__main__':
    print("Starting Streaming Performance Dashboard...")
    print("Dashboard will run on http://localhost:5003")
    print("Make sure to run the streaming applications first to collect data!")
    app.run(host='0.0.0.0', port=5003, debug=False)
