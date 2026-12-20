variable "name" {
  description = "Prefix for resource names."
  type        = string
}

variable "vpc_id" {
  description = "VPC of the load balancer and its targets."
  type        = string
}

variable "subnet_ids" {
  description = "Public subnets for the load balancer."
  type        = list(string)
}

variable "allowed_cidrs" {
  description = "CIDR blocks allowed to reach the listeners."
  type        = list(string)
}

variable "certificate_arn" {
  description = "ACM certificate ARN for HTTPS, or null for plain HTTP."
  type        = string
}

variable "container_port" {
  description = "Port the targets listen on."
  type        = number
}

variable "health_check_path" {
  description = "Path of the health check endpoint."
  type        = string
  default     = "/health"
}
