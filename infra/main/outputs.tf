output "api_url" {
  value = aws_apigatewayv2_api.http.api_endpoint
}

output "ecr_repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "api_key_ssm_parameter" {
  value = aws_ssm_parameter.api_key.name
}
