#!/usr/bin/env python3
"""
NeuroNav CLI - Command line interface for RTAB-Map SLAM
"""

import os
import json
import click
import time
import threading
from pathlib import Path
from datetime import datetime
from .rtabmap import RtabmapLauncher
from .pose_recorder import PoseRecorder, LivePoseMonitor
from .nav_bridge import NavigationBridgeLauncher


CONFIG_FILE = Path.home() / ".neuronav" / "config.json"


def load_config():
    """Load saved configuration"""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    return None


def save_config(config):
    """Save configuration"""
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)


@click.group()
def cli():
    """NeuroNav - RTAB-Map SLAM for RealSense and OAK-D Pro cameras"""
    pass


@cli.command()
def init():
    """Initialize NeuroNav with your camera configuration"""
    click.echo("Welcome to NeuroNav Setup!")
    click.echo("-" * 40)
    
    # Ask for camera type
    camera = click.prompt(
        "What camera are you using? (e.g., RealSense D435i, OAK-D Pro, etc.)",
        type=str
    )
    
    camera_lower = camera.lower()
    
    # Detect camera type
    if 'realsense' in camera_lower or 'd435' in camera_lower or 'd455' in camera_lower:
        camera_type = 'realsense'
        click.echo(f"✓ Detected RealSense camera configuration")
    elif 'oak' in camera_lower or 'oak-d' in camera_lower:
        camera_type = 'oak-d-pro'
        click.echo(f"✓ Detected OAK-D Pro camera configuration")
    else:
        click.echo(f"⚠ Unknown camera type: {camera}")
        camera_type = click.prompt(
            "Please choose: 'realsense' or 'oak-d-pro'",
            type=click.Choice(['realsense', 'oak-d-pro'])
        )
    
    # Ask for additional options
    enable_viz = click.confirm("Enable visualization (rtabmap_viz)?", default=True)
    
    # Save configuration
    config = {
        'camera_type': camera_type,
        'camera_name': camera,
        'enable_visualization': enable_viz
    }
    
    save_config(config)
    
    click.echo("\n✅ Configuration saved!")
    click.echo(f"Camera: {camera} ({camera_type})")
    click.echo(f"Visualization: {'Enabled' if enable_viz else 'Disabled'}")
    click.echo("\nYou can now run 'neuronav run' to start RTAB-Map")


@cli.command()
@click.option('--reset', is_flag=True, help='Reset database on start')
def run(reset):
    """Run RTAB-Map with saved configuration"""
    config = load_config()
    
    if not config:
        click.echo("❌ No configuration found. Please run 'neuronav init' first.")
        return
    
    click.echo(f"Starting RTAB-Map with {config['camera_name']}...")
    
    # Create launcher
    launcher = RtabmapLauncher()
    
    try:
        # Launch based on camera type
        if config['camera_type'] == 'realsense':
            launcher.launch_realsense(
                enable_viz=config['enable_visualization'],
                reset_db=reset
            )
        elif config['camera_type'] == 'oak-d-pro':
            launcher.launch_oak_d_pro(
                enable_viz=config['enable_visualization'],
                reset_db=reset
            )
        else:
            click.echo(f"❌ Unknown camera type: {config['camera_type']}")
            return
            
    except KeyboardInterrupt:
        click.echo("\n\nStopping RTAB-Map...")
        launcher.stop()
        click.echo("✅ RTAB-Map stopped")
    except Exception as e:
        click.echo(f"❌ Error: {e}")
        launcher.stop()


@cli.command()
def status():
    """Show current configuration"""
    config = load_config()
    
    if not config:
        click.echo("❌ No configuration found. Please run 'neuronav init' first.")
        return
    
    click.echo("Current NeuroNav Configuration:")
    click.echo("-" * 40)
    click.echo(f"Camera: {config['camera_name']} ({config['camera_type']})")
    click.echo(f"Visualization: {'Enabled' if config['enable_visualization'] else 'Disabled'}")


@cli.command()
@click.option('--output', '-o', default='pose.json', help='Output JSON file path')
@click.option('--topic', '-t', default='/localization_pose', help='ROS2 topic to subscribe to')
@click.option('--duration', '-d', type=int, help='Recording duration in seconds (default: continuous)')
def record_pose(output, topic, duration):
    """Record pose data from localization topic to JSON file"""
    click.echo(f"Recording pose data from topic: {topic}")
    click.echo(f"Output file: {output}")
    if duration:
        click.echo(f"Duration: {duration} seconds")
    else:
        click.echo("Duration: Continuous (press Ctrl+C to stop)")
    
    recorder = PoseRecorder(output_file=output, topic=topic)
    
    try:
        recorder.start()
        
        if duration:
            # Record for specified duration
            time.sleep(duration)
            recorder.stop()
            click.echo(f"\n✅ Recording completed. Saved {recorder.get_pose_count()} poses to {output}")
        else:
            # Record until interrupted
            click.echo("\nRecording... Press Ctrl+C to stop")
            while True:
                time.sleep(1)
                count = recorder.get_pose_count()
                click.echo(f"\rRecorded poses: {count}", nl=False)
                
    except KeyboardInterrupt:
        click.echo("\n\nStopping recording...")
        recorder.stop()
        click.echo(f"✅ Saved {recorder.get_pose_count()} poses to {output}")
    except Exception as e:
        click.echo(f"\n❌ Error: {e}")
        recorder.stop()


@cli.command()
@click.option('--topic', '-t', default='/localization_pose', help='ROS2 topic to subscribe to')
@click.option('--rate', '-r', default=1.0, type=float, help='Update rate in Hz')
@click.option('--json', 'output_json', is_flag=True, help='Output as JSON')
def get_pose(topic, rate, output_json):
    """Get live pose data from localization topic"""
    monitor = LivePoseMonitor(topic=topic)
    
    try:
        monitor.start()
        time.sleep(0.5)  # Wait for first message
        
        if output_json:
            # Single JSON output mode
            pose = monitor.get_latest_pose()
            if pose:
                click.echo(json.dumps(pose, indent=2))
            else:
                click.echo(json.dumps({"error": "No pose data available"}))
            monitor.stop()
        else:
            # Continuous display mode
            click.echo(f"Monitoring pose data from topic: {topic}")
            click.echo(f"Update rate: {rate} Hz")
            click.echo("Press Ctrl+C to stop\n")
            
            while True:
                pose = monitor.get_latest_pose()
                if pose:
                    # Clear previous lines
                    click.echo("\033[5A\033[K", nl=False)  # Move up 5 lines and clear
                    
                    # Display pose data
                    click.echo(f"Timestamp: {pose['timestamp']}")
                    click.echo(f"Frame ID: {pose['frame_id']}")
                    click.echo(f"Position: x={pose['position']['x']:.3f}, y={pose['position']['y']:.3f}, z={pose['position']['z']:.3f}")
                    click.echo(f"Orientation: x={pose['orientation']['x']:.3f}, y={pose['orientation']['y']:.3f}, z={pose['orientation']['z']:.3f}, w={pose['orientation']['w']:.3f}")
                else:
                    click.echo("Waiting for pose data...")
                
                time.sleep(1.0 / rate)
                
    except KeyboardInterrupt:
        click.echo("\n\nStopping pose monitor...")
        monitor.stop()
    except Exception as e:
        click.echo(f"❌ Error: {e}")
        monitor.stop()


@cli.command()
@click.option('--launch-nav2', is_flag=True, help='Also launch Nav2 navigation stack')
@click.option('--nav2-params', type=str, help='Path to Nav2 parameters file')
@click.option('--robot-type', type=click.Choice(['differential', 'omnidirectional', 'ackermann']), default='differential', help='Robot type for Nav2')
def navigate(launch_nav2, nav2_params, robot_type):
    """Bridge RTABMAP topics to Nav2 for autonomous navigation"""
    click.echo("Starting NeuroNav Navigation Bridge...")
    click.echo("-" * 40)
    
    # Check if RTABMAP is running by checking for key topics
    import subprocess
    try:
        result = subprocess.run(['ros2', 'topic', 'list'], capture_output=True, text=True)
        topics = result.stdout.strip().split('\n')
        
        required_topics = ['/map', '/odom', '/localization_pose']
        missing_topics = [t for t in required_topics if t not in topics]
        
        if missing_topics:
            click.echo("⚠️  Warning: The following RTABMAP topics are not available:")
            for topic in missing_topics:
                click.echo(f"   - {topic}")
            click.echo("\nPlease ensure RTABMAP is running with 'neuronav run' first.")
            if not click.confirm("Continue anyway?"):
                return
    except Exception as e:
        click.echo(f"⚠️  Could not check for ROS2 topics: {e}")
    
    # Create navigation bridge
    bridge = NavigationBridgeLauncher()
    
    try:
        # Start the bridge
        bridge.start()
        click.echo("✅ Navigation bridge started")
        click.echo("\nBridging topics:")
        click.echo("  - /localization_pose → /amcl_pose")
        click.echo("  - /map → /global_costmap/costmap")
        click.echo("  - /local_grid_obstacle → /local_costmap/costmap")
        click.echo("  - /goal_pose → /goal")
        
        # Launch Nav2 if requested
        nav2_process = None
        if launch_nav2:
            click.echo("\nLaunching Nav2 navigation stack...")
            
            nav2_cmd = ['ros2', 'launch', 'nav2_bringup', 'navigation_launch.py']
            
            if nav2_params:
                nav2_cmd.extend(['params_file:=' + nav2_params])
            else:
                click.echo("⚠️  No Nav2 parameters file specified. Using default parameters.")
                click.echo("   For better performance, specify a params file with --nav2-params")
            
            # Add robot type
            nav2_cmd.extend([f'robot_model_type:={robot_type}'])
            
            nav2_process = subprocess.Popen(nav2_cmd)
            click.echo("✅ Nav2 navigation stack launched")
        
        click.echo("\n🚀 Navigation bridge is running!")
        click.echo("You can now:")
        click.echo("  - Send navigation goals using RViz2 or 'ros2 topic pub /goal_pose'")
        click.echo("  - Monitor robot pose with 'neuronav get-pose'")
        click.echo("\nPress Ctrl+C to stop")
        
        # Wait until interrupted
        bridge.wait()
        
    except KeyboardInterrupt:
        click.echo("\n\nStopping navigation bridge...")
        bridge.stop()
        
        if nav2_process:
            click.echo("Stopping Nav2...")
            nav2_process.terminate()
            nav2_process.wait(timeout=5)
            
        click.echo("✅ Navigation bridge stopped")
    except Exception as e:
        click.echo(f"❌ Error: {e}")
        bridge.stop()
        if nav2_process:
            nav2_process.terminate()


if __name__ == '__main__':
    cli()
