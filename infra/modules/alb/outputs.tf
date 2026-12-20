output "dns_name" {
  description = "DNS name of the load balancer."
  value       = aws_lb.this.dns_name
}

output "arn_suffix" {
  description = "Load balancer ARN suffix, used as a CloudWatch dimension."
  value       = aws_lb.this.arn_suffix
}

output "security_group_id" {
  description = "Security group of the load balancer."
  value       = aws_security_group.alb.id
}

output "target_group_arn" {
  description = "ARN of the target group the service registers its tasks in."
  value       = aws_lb_target_group.app.arn

  # ECS refuses to create a service for a target group that no listener uses.
  depends_on = [
    aws_lb_listener.http_forward,
    aws_lb_listener.https,
  ]
}

output "target_group_arn_suffix" {
  description = "Target group ARN suffix, used as a CloudWatch dimension."
  value       = aws_lb_target_group.app.arn_suffix
}
