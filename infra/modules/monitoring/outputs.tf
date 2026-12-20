output "alarm_names" {
  description = "Names of all CloudWatch alarms in this module."
  value = concat(
    [
      aws_cloudwatch_metric_alarm.target_5xx.alarm_name,
      aws_cloudwatch_metric_alarm.unhealthy_hosts.alarm_name,
      aws_cloudwatch_metric_alarm.latency_p95.alarm_name,
    ],
    [for alarm in aws_cloudwatch_metric_alarm.utilization : alarm.alarm_name],
  )
}
