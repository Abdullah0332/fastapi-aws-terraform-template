locals {
  actions = var.sns_topic_arn == null ? [] : [var.sns_topic_arn]

  alb_dimensions = {
    LoadBalancer = var.alb_arn_suffix
    TargetGroup  = var.target_group_arn_suffix
  }

  ecs_dimensions = {
    ClusterName = var.cluster_name
    ServiceName = var.service_name
  }
}

resource "aws_cloudwatch_metric_alarm" "target_5xx" {
  alarm_name        = "${var.name}-target-5xx"
  alarm_description = "The app returned ${var.target_5xx_threshold} or more 5xx responses in 5 minutes."

  namespace   = "AWS/ApplicationELB"
  metric_name = "HTTPCode_Target_5XX_Count"
  dimensions  = local.alb_dimensions
  statistic   = "Sum"
  period      = 300

  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = var.target_5xx_threshold
  evaluation_periods  = 1

  # The metric is only reported when there are 5xx responses.
  treat_missing_data = "notBreaching"

  alarm_actions = local.actions
  ok_actions    = local.actions
}

resource "aws_cloudwatch_metric_alarm" "unhealthy_hosts" {
  alarm_name        = "${var.name}-unhealthy-hosts"
  alarm_description = "At least one task failed the load balancer health check for 3 minutes in a row."

  namespace   = "AWS/ApplicationELB"
  metric_name = "UnHealthyHostCount"
  dimensions  = local.alb_dimensions
  statistic   = "Maximum"
  period      = 60

  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  evaluation_periods  = 3
  treat_missing_data  = "notBreaching"

  alarm_actions = local.actions
  ok_actions    = local.actions
}

resource "aws_cloudwatch_metric_alarm" "latency_p95" {
  alarm_name        = "${var.name}-latency-p95"
  alarm_description = "p95 response time above ${var.p95_latency_threshold_seconds}s for 3 of the last 5 minutes."

  namespace          = "AWS/ApplicationELB"
  metric_name        = "TargetResponseTime"
  dimensions         = local.alb_dimensions
  extended_statistic = "p95"
  period             = 60

  comparison_operator = "GreaterThanThreshold"
  threshold           = var.p95_latency_threshold_seconds
  evaluation_periods  = 5
  datapoints_to_alarm = 3
  treat_missing_data  = "notBreaching"

  alarm_actions = local.actions
  ok_actions    = local.actions
}

resource "aws_cloudwatch_metric_alarm" "utilization" {
  for_each = {
    cpu    = "CPUUtilization"
    memory = "MemoryUtilization"
  }

  alarm_name        = "${var.name}-${each.key}-high"
  alarm_description = "Average ${each.key} use of the service above ${var.utilization_threshold_percent}% for 15 minutes."

  namespace   = "AWS/ECS"
  metric_name = each.value
  dimensions  = local.ecs_dimensions
  statistic   = "Average"
  period      = 300

  comparison_operator = "GreaterThanThreshold"
  threshold           = var.utilization_threshold_percent
  evaluation_periods  = 3

  # No data means no running tasks, which is worth an alarm of its own.
  treat_missing_data = "breaching"

  alarm_actions = local.actions
  ok_actions    = local.actions
}
