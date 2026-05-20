ui = true

storage "file" {
  path = "/vault/file"
}

listener "tcp" {
  address     = "0.0.0.0:8200"
  tls_disable = "true"  # TLS terminated at ingress in production
}

# In production: use auto-unseal with cloud KMS or HSM
# seal "awskms" { ... } or seal "gcpckms" { ... }
