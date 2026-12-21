#!/bin/bash
AWS_REGION="eu-west-1"
CODEBUILD_PROJECT_NAME="excelagent-build"

echo "Starting CodeBuild build..."
BUILD_OUTPUT=$(aws codebuild start-build --project-name "$CODEBUILD_PROJECT_NAME" --region "$AWS_REGION" --output json)

if [ $? -eq 0 ]; then
    BUILD_ID=$(echo "$BUILD_OUTPUT" | grep -o '"id": "[^"]*"' | head -1 | cut -d'"' -f4)
    echo "Build started successfully!"
    echo "Build ID: $BUILD_ID"
    echo ""
    echo "Monitoring build status (this will take 5-10 minutes)..."
    echo ""
    
    while true; do
        BUILD_STATUS=$(aws codebuild batch-get-builds --ids "$BUILD_ID" --region "$AWS_REGION" --query 'builds[0].buildStatus' --output text)
        BUILD_PHASE=$(aws codebuild batch-get-builds --ids "$BUILD_ID" --region "$AWS_REGION" --query 'builds[0].currentPhase' --output text)
        
        echo "[$(date +%T)] Phase: $BUILD_PHASE | Status: $BUILD_STATUS"
        
        if [ "$BUILD_STATUS" = "SUCCEEDED" ]; then
            echo ""
            echo "✅ Build completed successfully!"
            break
        elif [ "$BUILD_STATUS" = "FAILED" ] || [ "$BUILD_STATUS" = "FAULT" ] || [ "$BUILD_STATUS" = "TIMED_OUT" ] || [ "$BUILD_STATUS" = "STOPPED" ]; then
            echo ""
            echo "❌ Build failed with status: $BUILD_STATUS"
            exit 1
        fi
        
        sleep 15
    done
else
    echo "Failed to start build"
    exit 1
fi
