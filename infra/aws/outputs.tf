output "ecr_repository_url" {
  description = "Where scripts/deploy_aws.sh pushes the image."
  value       = aws_ecr_repository.this.repository_url
}

output "api_url" {
  description = "Public HTTPS address of the service."
  value       = local.deploy_function ? aws_apigatewayv2_stage.default[0].invoke_url : null
}
