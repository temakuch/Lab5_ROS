#include <gtest/gtest.h>
#include <rclcpp/rclcpp.hpp>
#include <geometry_msgs/msg/twist_stamped.hpp>
#include <nav_msgs/msg/odometry.hpp>
#include <chrono>

using namespace std::chrono_literals;

TEST(GazeboSimulationTest, LinearMotionCheck) {
  auto node = std::make_shared<rclcpp::Node>("cpp_motion_test_node");
  double current_x = 0.0;
  double sim_time = 0.0;
  bool odom_received = false;

  auto sub = node->create_subscription<nav_msgs::msg::Odometry>(
    "/odom", 10, [&](const nav_msgs::msg::Odometry::SharedPtr msg) {
      current_x = msg->pose.pose.position.x;
      sim_time = msg->header.stamp.sec + msg->header.stamp.nanosec * 1e-9;
      odom_received = true;
    });

  auto pub = node->create_publisher<geometry_msgs::msg::TwistStamped>("/cmd_vel", 10);

  while (rclcpp::ok() && !odom_received) {
    rclcpp::spin_some(node);
    std::this_thread::sleep_for(50ms);
  }

  const double x_init = current_x;
  const double t_start = sim_time;

  while (rclcpp::ok() && (sim_time - t_start) < 3.0) {
    geometry_msgs::msg::TwistStamped cmd;
    cmd.header.stamp = node->now();
    cmd.twist.linear.x = 0.2;
    pub->publish(cmd);
    rclcpp::spin_some(node);
    std::this_thread::sleep_for(50ms);
  }

  geometry_msgs::msg::TwistStamped stop_cmd;
  pub->publish(stop_cmd);
  rclcpp::spin_some(node);

  const double x_new = current_x;
  EXPECT_NEAR(x_new, x_init + 0.6, 0.05);
}

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  ::testing::InitGoogleTest(&argc, argv);
  int res = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return res;
}