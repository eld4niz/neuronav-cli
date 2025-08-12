#!/usr/bin/env python3
"""
Navigation Bridge for RTABMAP to Nav2
Subscribes to RTABMAP topics and publishes them in Nav2-compatible formats
"""

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, TransformStamped
from nav_msgs.msg import OccupancyGrid, Odometry
from sensor_msgs.msg import PointCloud2
from tf2_ros import TransformBroadcaster, StaticTransformBroadcaster
import tf2_geometry_msgs
import numpy as np
from typing import Optional, Dict, Any
import threading
import time


class NavigationBridge(Node):
    """Bridge between RTABMAP and Nav2 navigation stack"""
    
    def __init__(self):
        super().__init__('neuronav_nav_bridge')
        
        # QoS profiles
        self.qos_reliable = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            durability=DurabilityPolicy.VOLATILE
        )
        
        self.qos_best_effort = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            durability=DurabilityPolicy.VOLATILE
        )
        
        # Transform broadcasters
        self.tf_broadcaster = TransformBroadcaster(self)
        self.static_tf_broadcaster = StaticTransformBroadcaster(self)
        
        # Initialize subscribers and publishers
        self._setup_subscribers()
        self._setup_publishers()
        
        # State tracking
        self.last_pose = None
        self.last_map = None
        self.map_frame = 'map'
        self.odom_frame = 'odom'
        self.base_frame = 'base_link'
        self.camera_frame = 'camera_link'  # RTABMAP uses camera_link
        
        # Rate limiting for pose publishing
        self.pose_publish_rate = 10.0  # Hz
        self.last_pose_publish_time = 0
        
        # Timer for publishing static transforms
        self.transform_timer = self.create_timer(1.0, self.publish_static_transforms)
        
        self.get_logger().info('Navigation Bridge initialized')
        
    def _setup_subscribers(self):
        """Set up subscribers to RTABMAP topics"""
        
        # Localization pose from RTABMAP
        self.pose_sub = self.create_subscription(
            PoseStamped,
            '/localization_pose',
            self.localization_pose_callback,
            self.qos_reliable
        )
        
        # Map from RTABMAP
        self.map_sub = self.create_subscription(
            OccupancyGrid,
            '/map',
            self.map_callback,
            self.qos_reliable
        )
        
        # Odometry from RTABMAP
        self.odom_sub = self.create_subscription(
            Odometry,
            '/odom',
            self.odom_callback,
            self.qos_reliable
        )
        
        # Goal from Nav2 (to forward to RTABMAP if needed)
        self.goal_sub = self.create_subscription(
            PoseStamped,
            '/goal_pose',
            self.goal_callback,
            self.qos_reliable
        )
        
        # Global costmap obstacles
        self.obstacles_sub = self.create_subscription(
            PointCloud2,
            '/cloud_obstacles',
            self.obstacles_callback,
            self.qos_best_effort
        )
        
        # Local grid obstacles for local costmap
        self.local_grid_sub = self.create_subscription(
            OccupancyGrid,
            '/local_grid_obstacle',
            self.local_grid_callback,
            self.qos_best_effort
        )
        
    def _setup_publishers(self):
        """Set up publishers for Nav2 topics"""
        
        # AMCL pose for Nav2
        self.amcl_pose_pub = self.create_publisher(
            PoseWithCovarianceStamped,
            '/amcl_pose',
            self.qos_reliable
        )
        
        # Initial pose for Nav2
        self.initial_pose_pub = self.create_publisher(
            PoseWithCovarianceStamped,
            '/initialpose',
            self.qos_reliable
        )
        
        # Costmap updates (if needed)
        self.costmap_pub = self.create_publisher(
            OccupancyGrid,
            '/global_costmap/costmap',
            self.qos_reliable
        )
        
        # Local costmap
        self.local_costmap_pub = self.create_publisher(
            OccupancyGrid,
            '/local_costmap/costmap',
            self.qos_reliable
        )
        
        # Goal for RTABMAP (if needed)
        self.rtabmap_goal_pub = self.create_publisher(
            PoseStamped,
            '/goal',
            self.qos_reliable
        )
        
        # Republish odometry with corrected frame IDs
        self.odom_pub = self.create_publisher(
            Odometry,
            '/odom_remapped',
            self.qos_reliable
        )
        
    def localization_pose_callback(self, msg: PoseStamped):
        """Handle localization pose from RTABMAP"""
        current_time = time.time()
        
        # Rate limit pose publishing
        if current_time - self.last_pose_publish_time < 1.0 / self.pose_publish_rate:
            return
            
        self.last_pose_publish_time = current_time
        self.last_pose = msg
        
        # Convert to PoseWithCovarianceStamped for Nav2
        amcl_pose = PoseWithCovarianceStamped()
        amcl_pose.header = msg.header
        amcl_pose.header.frame_id = self.map_frame
        amcl_pose.pose.pose = msg.pose
        
        # Set covariance (diagonal matrix with small uncertainties)
        # [x, y, z, roll, pitch, yaw]
        covariance = np.zeros(36)
        covariance[0] = 0.01  # x
        covariance[7] = 0.01  # y
        covariance[14] = 0.01  # z
        covariance[21] = 0.01  # roll
        covariance[28] = 0.01  # pitch
        covariance[35] = 0.01  # yaw
        amcl_pose.pose.covariance = covariance.tolist()
        
        # Publish for Nav2
        self.amcl_pose_pub.publish(amcl_pose)
        
        # Also publish as initial pose for Nav2 initialization
        if self.last_pose_publish_time < 5.0:  # First 5 seconds
            self.initial_pose_pub.publish(amcl_pose)
            
    def map_callback(self, msg: OccupancyGrid):
        """Handle map from RTABMAP"""
        self.last_map = msg
        
        # Forward to Nav2 global costmap
        self.costmap_pub.publish(msg)
        
        self.get_logger().info(f'Received map update: {msg.info.width}x{msg.info.height}')
        
    def odom_callback(self, msg: Odometry):
        """Handle odometry from RTABMAP"""
        # Validate quaternion to avoid NaN values
        qx = msg.pose.pose.orientation.x
        qy = msg.pose.pose.orientation.y
        qz = msg.pose.pose.orientation.z
        qw = msg.pose.pose.orientation.w
        
        # Check for NaN or invalid quaternion
        if (np.isnan(qx) or np.isnan(qy) or np.isnan(qz) or np.isnan(qw) or
            (qx == 0 and qy == 0 and qz == 0 and qw == 0)):
            # Use identity quaternion if invalid
            qx, qy, qz, qw = 0.0, 0.0, 0.0, 1.0
            
        # Normalize quaternion
        norm = np.sqrt(qx*qx + qy*qy + qz*qz + qw*qw)
        if norm > 0:
            qx /= norm
            qy /= norm
            qz /= norm
            qw /= norm
        else:
            qx, qy, qz, qw = 0.0, 0.0, 0.0, 1.0
        
        # RTABMAP publishes odom with camera_link as child frame
        # We need to republish with base_link for Nav2
        odom_msg = Odometry()
        odom_msg.header = msg.header
        odom_msg.header.frame_id = self.odom_frame
        odom_msg.child_frame_id = self.base_frame  # Nav2 expects base_link
        odom_msg.pose = msg.pose
        odom_msg.pose.pose.orientation.x = qx
        odom_msg.pose.pose.orientation.y = qy
        odom_msg.pose.pose.orientation.z = qz
        odom_msg.pose.pose.orientation.w = qw
        odom_msg.twist = msg.twist
        
        # Also publish the transform
        t = TransformStamped()
        t.header = odom_msg.header
        t.child_frame_id = self.base_frame
        t.transform.translation.x = msg.pose.pose.position.x
        t.transform.translation.y = msg.pose.pose.position.y
        t.transform.translation.z = msg.pose.pose.position.z
        t.transform.rotation.x = qx
        t.transform.rotation.y = qy
        t.transform.rotation.z = qz
        t.transform.rotation.w = qw
        
        self.tf_broadcaster.sendTransform(t)
        
        # Also publish the remapped odometry
        self.odom_pub.publish(odom_msg)
            
    def goal_callback(self, msg: PoseStamped):
        """Handle goal from Nav2 and forward to RTABMAP"""
        self.get_logger().info(f'Received navigation goal: ({msg.pose.position.x:.2f}, {msg.pose.position.y:.2f})')
        
        # Forward to RTABMAP
        rtabmap_goal = PoseStamped()
        rtabmap_goal.header = msg.header
        rtabmap_goal.header.frame_id = self.map_frame
        rtabmap_goal.pose = msg.pose
        
        self.rtabmap_goal_pub.publish(rtabmap_goal)
        
    def obstacles_callback(self, msg: PointCloud2):
        """Handle obstacle point cloud from RTABMAP"""
        # This could be converted to costmap updates if needed
        pass
        
    def local_grid_callback(self, msg: OccupancyGrid):
        """Handle local grid obstacles from RTABMAP"""
        # Forward to Nav2 local costmap
        self.local_costmap_pub.publish(msg)
        
    def publish_static_transforms(self):
        """Publish static transform between camera_link and base_link"""
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id = self.camera_frame  # camera_link
        t.child_frame_id = self.base_frame     # base_link
        
        # Assuming camera is at the same position as base_link for simplicity
        # Adjust these values based on your robot's actual configuration
        t.transform.translation.x = 0.0
        t.transform.translation.y = 0.0
        t.transform.translation.z = 0.0
        t.transform.rotation.x = 0.0
        t.transform.rotation.y = 0.0
        t.transform.rotation.z = 0.0
        t.transform.rotation.w = 1.0
        
        self.static_tf_broadcaster.sendTransform(t)


class NavigationBridgeLauncher:
    """Launcher for the navigation bridge"""
    
    def __init__(self):
        self.node = None
        self.executor = None
        self.thread = None
        self.running = False
        
    def start(self):
        """Start the navigation bridge"""
        if self.running:
            return
            
        self.running = True
        rclpy.init()
        
        self.node = NavigationBridge()
        self.executor = rclpy.executors.SingleThreadedExecutor()
        self.executor.add_node(self.node)
        
        # Run in separate thread
        self.thread = threading.Thread(target=self._run)
        self.thread.start()
        
    def _run(self):
        """Run the executor"""
        try:
            while self.running:
                self.executor.spin_once(timeout_sec=0.1)
        except Exception as e:
            print(f"Navigation bridge error: {e}")
        finally:
            self.stop()
            
    def stop(self):
        """Stop the navigation bridge"""
        self.running = False
        
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
            
        if self.node:
            self.node.destroy_node()
            
        if rclpy.ok():
            rclpy.shutdown()
            
    def wait(self):
        """Wait for the bridge to finish"""
        if self.thread:
            self.thread.join()