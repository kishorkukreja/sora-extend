# Sora Extend - Deployment Guide

This guide provides detailed instructions for deploying the Sora Extend web application to Google Cloud Platform (GCP).

## Table of Contents

1. [Local Testing](#local-testing)
2. [GCP Cloud Run Deployment](#gcp-cloud-run-deployment)
3. [GCP Compute Engine Deployment](#gcp-compute-engine-deployment)
4. [Production Best Practices](#production-best-practices)

---

## Local Testing

Before deploying to GCP, test the application locally:

### 1. Quick Start with Docker

```bash
# Clone repository
git clone <repository-url>
cd sora-extend

# Create .env file
cp .env.example .env

# Edit .env with your credentials
nano .env

# Start application
./start.sh
```

Access at: http://localhost:8000/login

### 2. Manual Testing (without Docker)

```bash
# Install dependencies
cd backend
pip install -r requirements.txt

# Set environment variables
export OPENAI_API_KEY=your-key
export SECRET_KEY=your-secret

# Run server
uvicorn app.main:app --reload

# In another terminal, serve frontend
cd ../frontend
python -m http.server 8080
```

---

## GCP Cloud Run Deployment

Cloud Run is ideal for serverless, auto-scaling deployments.

### Prerequisites

- GCP account with billing enabled
- `gcloud` CLI installed and configured
- OpenAI API key

### Step 1: Setup GCP Project

```bash
# Login to GCP
gcloud auth login

# Set project
export PROJECT_ID=your-project-id
gcloud config set project $PROJECT_ID

# Enable required APIs
gcloud services enable run.googleapis.com
gcloud services enable containerregistry.googleapis.com
gcloud services enable cloudbuild.googleapis.com
```

### Step 2: Build and Push Docker Image

```bash
# Build image
docker build -t gcr.io/$PROJECT_ID/sora-extend .

# Configure Docker for GCR
gcloud auth configure-docker

# Push image
docker push gcr.io/$PROJECT_ID/sora-extend
```

### Step 3: Deploy to Cloud Run

```bash
# Deploy
gcloud run deploy sora-extend \
  --image gcr.io/$PROJECT_ID/sora-extend \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars OPENAI_API_KEY=your-openai-key,SECRET_KEY=your-secret-key \
  --memory 2Gi \
  --timeout 3600 \
  --cpu 2 \
  --max-instances 10 \
  --min-instances 0
```

### Step 4: Get Service URL

```bash
gcloud run services describe sora-extend \
  --platform managed \
  --region us-central1 \
  --format 'value(status.url)'
```

### Step 5: Setup Cloud SQL (Optional but Recommended)

For production, use Cloud SQL instead of SQLite:

```bash
# Create PostgreSQL instance
gcloud sql instances create sora-extend-db \
  --database-version=POSTGRES_14 \
  --tier=db-f1-micro \
  --region=us-central1

# Create database
gcloud sql databases create soraextend \
  --instance=sora-extend-db

# Create user
gcloud sql users create sorauser \
  --instance=sora-extend-db \
  --password=secure-password

# Get connection name
gcloud sql instances describe sora-extend-db \
  --format='value(connectionName)'
```

Update Cloud Run deployment:

```bash
gcloud run deploy sora-extend \
  --image gcr.io/$PROJECT_ID/sora-extend \
  --add-cloudsql-instances PROJECT_ID:REGION:INSTANCE_NAME \
  --set-env-vars DATABASE_URL=postgresql://sorauser:password@/soraextend?host=/cloudsql/PROJECT_ID:REGION:INSTANCE_NAME
```

### Step 6: Setup Cloud Storage (Recommended)

Store videos in Cloud Storage instead of local filesystem:

```bash
# Create bucket
gsutil mb gs://$PROJECT_ID-sora-videos

# Grant Cloud Run service account access
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com \
  --role roles/storage.objectAdmin
```

---

## GCP Compute Engine Deployment

For more control and persistent storage, use Compute Engine.

### Step 1: Create VM Instance

```bash
# Create VM
gcloud compute instances create sora-extend-vm \
  --zone=us-central1-a \
  --machine-type=n1-standard-2 \
  --boot-disk-size=50GB \
  --image-family=ubuntu-2004-lts \
  --image-project=ubuntu-os-cloud \
  --tags=http-server,https-server
```

### Step 2: Configure Firewall

```bash
# Allow HTTP traffic
gcloud compute firewall-rules create allow-http \
  --allow tcp:80 \
  --target-tags http-server

# Allow HTTPS traffic
gcloud compute firewall-rules create allow-https \
  --allow tcp:443 \
  --target-tags https-server

# Allow custom port (if needed)
gcloud compute firewall-rules create allow-8000 \
  --allow tcp:8000 \
  --target-tags http-server
```

### Step 3: Connect to VM

```bash
gcloud compute ssh sora-extend-vm --zone=us-central1-a
```

### Step 4: Install Dependencies on VM

```bash
# Update system
sudo apt-get update
sudo apt-get upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Install Git
sudo apt-get install -y git
```

### Step 5: Deploy Application

```bash
# Clone repository
git clone <repository-url>
cd sora-extend

# Create .env file
nano .env
# Add your credentials

# Start application
docker-compose up -d

# Check status
docker-compose ps
docker-compose logs -f
```

### Step 6: Setup Nginx Reverse Proxy (Optional)

```bash
# Install Nginx
sudo apt-get install -y nginx

# Create Nginx config
sudo nano /etc/nginx/sites-available/sora-extend
```

Add this configuration:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable and restart:

```bash
sudo ln -s /etc/nginx/sites-available/sora-extend /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### Step 7: Setup SSL with Let's Encrypt

```bash
# Install Certbot
sudo apt-get install -y certbot python3-certbot-nginx

# Get certificate
sudo certbot --nginx -d your-domain.com

# Auto-renewal is set up automatically
```

---

## Production Best Practices

### 1. Environment Variables

Never hardcode secrets. Use GCP Secret Manager:

```bash
# Create secret
echo -n "your-openai-key" | gcloud secrets create openai-api-key --data-file=-

# Grant access to Cloud Run
gcloud secrets add-iam-policy-binding openai-api-key \
  --member=serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor
```

Update Dockerfile to use secrets:

```dockerfile
# Add to Dockerfile
RUN --mount=type=secret,id=openai_key \
    echo "OPENAI_API_KEY=$(cat /run/secrets/openai_key)" >> /etc/environment
```

### 2. Database Backups

```bash
# Automated backups for Cloud SQL
gcloud sql backups create \
  --instance=sora-extend-db \
  --description="Manual backup"

# Schedule automated backups
gcloud sql instances patch sora-extend-db \
  --backup-start-time=03:00
```

### 3. Monitoring and Logging

```bash
# View Cloud Run logs
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=sora-extend" --limit 50

# Setup alerts
gcloud alpha monitoring policies create \
  --notification-channels=CHANNEL_ID \
  --display-name="Sora Extend Errors" \
  --condition-display-name="Error Rate" \
  --condition-threshold-value=1 \
  --condition-threshold-duration=60s
```

### 4. Scaling Configuration

For Cloud Run:

```bash
# Auto-scaling
gcloud run services update sora-extend \
  --min-instances=1 \
  --max-instances=100 \
  --concurrency=80
```

For Compute Engine:

```bash
# Create instance template
gcloud compute instance-templates create sora-extend-template \
  --machine-type=n1-standard-2 \
  --boot-disk-size=50GB

# Create managed instance group
gcloud compute instance-groups managed create sora-extend-group \
  --base-instance-name=sora-extend \
  --template=sora-extend-template \
  --size=2 \
  --zone=us-central1-a

# Setup auto-scaling
gcloud compute instance-groups managed set-autoscaling sora-extend-group \
  --max-num-replicas=10 \
  --min-num-replicas=2 \
  --target-cpu-utilization=0.6 \
  --zone=us-central1-a
```

### 5. Security Checklist

- [ ] Use HTTPS only (SSL/TLS)
- [ ] Rotate SECRET_KEY regularly
- [ ] Use strong passwords
- [ ] Enable CORS only for trusted origins
- [ ] Use Cloud SQL with private IP
- [ ] Enable VPC Service Controls
- [ ] Use Identity-Aware Proxy (IAP) if needed
- [ ] Regular security updates
- [ ] Enable Cloud Armor for DDoS protection
- [ ] Use separate service accounts with minimal permissions

### 6. Cost Optimization

```bash
# Set budget alerts
gcloud billing budgets create \
  --billing-account=BILLING_ACCOUNT_ID \
  --display-name="Sora Extend Budget" \
  --budget-amount=100USD

# Use preemptible VMs for Compute Engine (cheaper)
gcloud compute instances create sora-extend-vm \
  --preemptible \
  --machine-type=n1-standard-2
```

### 7. Update Deployment

```bash
# For Cloud Run
docker build -t gcr.io/$PROJECT_ID/sora-extend:v2 .
docker push gcr.io/$PROJECT_ID/sora-extend:v2
gcloud run deploy sora-extend --image gcr.io/$PROJECT_ID/sora-extend:v2

# For Compute Engine
ssh into-vm
cd sora-extend
git pull
docker-compose down
docker-compose up -d --build
```

---

## Troubleshooting

### Cloud Run Issues

**"Container failed to start"**
- Check logs: `gcloud run logs read --service=sora-extend`
- Verify environment variables are set correctly
- Ensure memory limits are sufficient (2Gi minimum)

**"Request timeout"**
- Increase timeout: `--timeout 3600`
- Check video generation is working properly

### Compute Engine Issues

**Cannot connect to VM**
- Check firewall rules
- Verify SSH key is configured
- Use `gcloud compute ssh` instead of direct SSH

**Application not accessible**
- Check if Docker containers are running: `docker-compose ps`
- Check Nginx status: `sudo systemctl status nginx`
- Review logs: `docker-compose logs -f`

---

## Support

For issues and questions:
- GitHub Issues: [repository-url]/issues
- Documentation: README.md

---

**Note**: Replace placeholders like `your-project-id`, `your-domain.com`, and API keys with actual values.
