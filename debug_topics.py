#!/usr/bin/env python3
"""
Debug script to check ROS2 topics and diagnose RTAB-Map issues
"""

import subprocess
import time
import sys

def check_ros2():
    """Check if ROS2 is properly set up"""
    try:
        result = subprocess.run(["ros2", "topic", "list"], capture_output=True, text=True)
        if result.returncode != 0:
            print("ERROR: ROS2 is not properly set up!")
            print("Make sure to source ROS2: source /opt/ros/$ROS_DISTRO/setup.bash")
            return False
        return True
    except FileNotFoundError:
        print("ERROR: ros2 command not found!")
        return False

def list_topics():
    """List all ROS2 topics"""
    print("\n=== Current ROS2 Topics ===")
    subprocess.run(["ros2", "topic", "list"])

def check_camera_topics():
    """Check if camera topics are being published"""
    print("\n=== Checking Camera Topics ===")
    camera_topics = [
        "/color/image_raw",
        "/aligned_depth_to_color/image_raw",
        "/color/camera_info",
        "/imu"
    ]
    
    for topic in camera_topics:
        result = subprocess.run(["ros2", "topic", "hz", topic, "--window", "1"], 
                              capture_output=True, text=True, timeout=2)
        if "average rate" in result.stdout:
            print(f"✓ {topic} is publishing")
        else:
            print(f"✗ {topic} is NOT publishing")

def check_rtabmap_topics():
    """Check if RTAB-Map topics are being published"""
    print("\n=== Checking RTAB-Map Topics ===")
    rtabmap_topics = [
        "/odom",
        "/rtabmap/odom",
        "/rtabmap/localization_pose",
        "/rtabmap/info",
        "/rtabmap/cloud_map"
    ]
    
    for topic in rtabmap_topics:
        try:
            result = subprocess.run(["ros2", "topic", "hz", topic, "--window", "1"], 
                                  capture_output=True, text=True, timeout=2)
            if "average rate" in result.stdout:
                print(f"✓ {topic} is publishing")
            else:
                print(f"✗ {topic} is NOT publishing")
        except subprocess.TimeoutExpired:
            print(f"✗ {topic} is NOT publishing (timeout)")

def echo_odom():
    """Echo odometry messages"""
    print("\n=== Odometry Messages ===")
    print("Listening for odometry on /odom...")
    try:
        subprocess.run(["ros2", "topic", "echo", "/odom", "--once"], timeout=5)
    except subprocess.TimeoutExpired:
        print("No odometry messages received!")

def main():
    print("RTAB-Map Debug Tool")
    print("==================")
    
    if not check_ros2():
        sys.exit(1)
    
    list_topics()
    time.sleep(1)
    
    check_camera_topics()
    time.sleep(1)
    
    check_rtabmap_topics()
    time.sleep(1)
    
    echo_odom()
    
    print("\n=== Diagnostics Complete ===")
    print("\nIf camera topics are not publishing:")
    print("  - Check if RealSense is connected: rs-enumerate-devices")
    print("  - Launch camera manually: ros2 launch realsense2_camera rs_launch.py")
    print("\nIf RTAB-Map topics are not publishing:")
    print("  - Check if rtabmap_ros is installed: ros2 pkg list | grep rtabmap")
    print("  - Check for errors in the terminal where you ran the script")

if __name__ == "__main__":
    main()
