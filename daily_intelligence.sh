#!/bin/bash
# Zenith Morning Intelligence Automation Script
PROJECT_ROOT="/home/siya/Documents/native/linux/projects/research_paper_explainer"
PYTHON_EXEC="/home/siya/miniconda3/envs/velli/bin/python3"

cd $PROJECT_ROOT
export PYTHONPATH=$PYTHONPATH:$PROJECT_ROOT

echo "🌅 [$(date)] Starting Morning Intelligence Loop..." >> $PROJECT_ROOT/zenith_output/automation.log
$PYTHON_EXEC backend/tools/morning_intelligence.py >> $PROJECT_ROOT/zenith_output/automation.log 2>&1
echo "🏁 [$(date)] Morning Intelligence Loop Complete." >> $PROJECT_ROOT/zenith_output/automation.log
