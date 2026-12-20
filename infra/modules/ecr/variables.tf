variable "name" {
  description = "Repository name."
  type        = string
}

variable "images_to_keep" {
  description = "Number of images to keep. Older ones are expired."
  type        = number
}
