#!/usr/bin/env python3
"""
Pose Recorder - Records pose data from ROS2 topics to JSON
"""

import json
import threading
from datetime import datetime
from typing import List, Dict, Any, Optional

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped


class PoseRecorder:
    """Records pose data from ROS2 localization topics"""
    
    def __init__(self, output_file: str = "pose.json", topic: str = "/localization_pose"):
        self.output_file = output_file
        self.topic = topic
        self.poses: List[Dict[str, Any]] = []
        self.recording = False
        self.node = None
        self.ros_thread = None
        self._lock = threading.Lock()
        
    def start(self):
        """Start recording poses"""
        self.recording = True
        self.poses = []
        
        # Initialize ROS2
        if not rclpy.ok():
            rclpy.init()
        
        # Create node
        self.node = Node("pose_recorder")
        
        # Subscribe to pose topic
        self.node.create_subscription(
            PoseWithCovarianceStamped,
            self.topic,
            self._pose_callback,
            10
        )
        
        # Start ROS2 spinning in separate thread
        self.ros_thread = threading.Thread(target=self._ros_spin)
        self.ros_thread.start()
        
    def stop(self):
        """Stop recording and save data"""
        self.recording = False
        
        # Save poses to file
        self._save_poses()
        
        # Cleanup ROS2
        if self.node:
            self.node.destroy_node()
            self.node = None
        
        if self.ros_thread:
            self.ros_thread.join(timeout=2)
            
    def get_pose_count(self) -> int:
        """Get number of recorded poses"""
        with self._lock:
            return len(self.poses)
    
    def _pose_callback(self, msg: PoseWithCovarianceStamped):
        """Callback for pose messages"""
        if not self.recording:
            return
        
        # Extract pose data
        pose = msg.pose.pose
        
        # Create pose entry
        pose_data = {
            "timestamp": datetime.now().isoformat(),
            "header": {
                "frame_id": msg.header.frame_id,
                "stamp": {
                    "sec": msg.header.stamp.sec,
                    "nanosec": msg.header.stamp.nanosec
                }
            },
            "position": {
                "x": pose.position.x,
                "y": pose.position.y,
                "z": pose.position.z
            },
            "orientation": {
                "x": pose.orientation.x,
                "y": pose.orientation.y,
                "z": pose.orientation.z,
                "w": pose.orientation.w
            },
            "covariance": list(msg.pose.covariance)  # 6x6 covariance matrix as list
        }
        
        # Add to poses list
        with self._lock:
            self.poses.append(pose_data)
    
    def _ros_spin(self):
        """ROS2 spinning thread"""
        while self.recording and rclpy.ok():
            rclpy.spin_once(self.node, timeout_sec=0.1)
    
    def _save_poses(self):
        """Save poses to JSON file"""
        with self._lock:
            data = {
                "metadata": {
                    "topic": self.topic,
                    "total_poses": len(self.poses),
                    "start_time": self.poses[0]["timestamp"] if self.poses else None,
                    "end_time": self.poses[-1]["timestamp"] if self.poses else None,
                    "description": "Robot localization poses for navigation"
                },
                "poses": self.poses
            }
        
        # Write to file
        with open(self.output_file, 'w') as f:
            json.dump(data, f, indent=2)


class LivePoseMonitor:
    """Monitor live pose data from ROS2 topics"""
    
    def __init__(self, topic: str = "/localization_pose"):
        self.topic = topic
        self.latest_pose: Optional[Dict[str, Any]] = None
        self.monitoring = False
        self.node = None
        self.ros_thread = None
        self._lock = threading.Lock()
        
    def start(self):
        """Start monitoring poses"""
        self.monitoring = True
        
        # Initialize ROS2
        if not rclpy.ok():
            rclpy.init()
        
        # Create node
        self.node = Node("live_pose_monitor")
        
        # Subscribe to pose topic
        self.node.create_subscription(
            PoseWithCovarianceStamped,
            self.topic,
            self._pose_callback,
            10
        )
        
        # Start ROS2 spinning in separate thread
        self.ros_thread = threading.Thread(target=self._ros_spin)
        self.ros_thread.start()
        
    def stop(self):
        """Stop monitoring"""
        self.monitoring = False
        
        # Cleanup ROS2
        if self.node:
            self.node.destroy_node()
            self.node = None
        
        if self.ros_thread:
            self.ros_thread.join(timeout=2)
    
    def get_latest_pose(self) -> Optional[Dict[str, Any]]:
        """Get the latest pose data"""
        with self._lock:
            return self.latest_pose.copy() if self.latest_pose else None
    
    def _pose_callback(self, msg: PoseWithCovarianceStamped):
        """Callback for pose messages"""
        if not self.monitoring:
            return
        
        # Extract pose data
        pose = msg.pose.pose
        
        # Update latest pose
        with self._lock:
            self.latest_pose = {
                "timestamp": datetime.now().isoformat(),
                "frame_id": msg.header.frame_id,
                "position": {
                    "x": pose.position.x,
                    "y": pose.position.y,
                    "z": pose.position.z
                },
                "orientation": {
                    "x": pose.orientation.x,
                    "y": pose.orientation.y,
                    "z": pose.orientation.z,
                    "w": pose.orientation.w
                }
            }
    
    def _ros_spin(self):
        """ROS2 spinning thread"""
        while self.monitoring and rclpy.ok():
            rclpy.spin_once(self.node, timeout_sec=0.1)
