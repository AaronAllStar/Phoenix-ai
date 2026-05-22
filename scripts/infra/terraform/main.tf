# =============================================================================
# Phoenix AaaS — Infrastructure as Code (Terraform)
# Example for provisioning GPU-enabled nodes
# =============================================================================

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    # Example for Proxmox / vSphere or AWS
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

resource "aws_instance" "phoenix_gpu_node" {
  ami           = var.gpu_ami_id
  instance_type = "g4dn.xlarge" # NVIDIA T4 Tensor Core GPU

  key_name      = var.key_name
  user_data     = file("${path.module}/setup-gpu.sh")

  root_block_device {
    volume_size = 200
    volume_type = "gp3"
  }

  tags = {
    Name = "phoenix-gpu-node"
    Environment = "production"
  }
}

output "instance_ip" {
  value = aws_instance.phoenix_gpu_node.public_ip
}
