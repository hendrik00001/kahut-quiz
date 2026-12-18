terraform {
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}

provider "kubernetes" {
  config_path = pathexpand("~/.kube/config")
}

resource "kubernetes_config_map" "kerstquiz" {
  metadata {
    name = "kerstquiz-config"
  }

  data = {
    "settings.json" = file("${path.module}/../config/settings.json")
  }
}

resource "kubernetes_secret" "kerstquiz" {
  metadata {
    name = "kerstquiz-secrets"
  }

  data = {
    "secrets.json" = file("${path.module}/../config/secrets.json")
  }
}

resource "kubernetes_deployment" "kerstquiz" {
  metadata {
    name = "kerstquiz"
    labels = {
      app = "kerstquiz"
    }
  }

  spec {
    replicas = 1

    selector {
      match_labels = {
        app = "kerstquiz"
      }
    }

    template {
      metadata {
        labels = {
          app = "kerstquiz"
        }
      }

      spec {
        container {
          name              = "kerstquiz"
          image             = "kerstquiz-smoke:latest"
          image_pull_policy = "Never"

          port {
            name           = "http"
            container_port = 8000
            protocol       = "TCP"
          }

          readiness_probe {
            http_get {
              path = "/"
              port = 8000
            }

            initial_delay_seconds = 3
            period_seconds        = 10
          }

          liveness_probe {
            http_get {
              path = "/"
              port = 8000
            }

            initial_delay_seconds = 10
            period_seconds        = 20
          }

          volume_mount {
            name       = "quiz-settings"
            mount_path = "/app/config/settings.json"
            sub_path   = "settings.json"
            read_only  = true
          }

          volume_mount {
            name       = "quiz-secrets"
            mount_path = "/app/config/secrets.json"
            sub_path   = "secrets.json"
            read_only  = true
          }
        }

        volume {
          name = "quiz-settings"

          config_map {
            name = kubernetes_config_map.kerstquiz.metadata[0].name

            items {
              key  = "settings.json"
              path = "settings.json"
            }
          }
        }

        volume {
          name = "quiz-secrets"

          secret {
            secret_name = kubernetes_secret.kerstquiz.metadata[0].name

            items {
              key  = "secrets.json"
              path = "secrets.json"
            }
          }
        }
      }
    }
  }
}

resource "kubernetes_service" "kerstquiz" {
  metadata {
    name = "kerstquiz"
    labels = {
      app = "kerstquiz"
    }
  }

  spec {
    type = "LoadBalancer"

    selector = {
      app = "kerstquiz"
    }

    port {
      name        = "http"
      port        = 8000
      target_port = 8000
      protocol    = "TCP"
    }
  }
}
