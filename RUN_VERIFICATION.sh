#!/bin/bash
echo "=== INDIVIDUAL MODULE TESTING ==="

PYTHON_EXEC="/home/siya/miniconda3/envs/velli/bin/python"

echo ""
echo "[TEST 01] Embedding Model (FP16 Sequential)"
$PYTHON_EXEC test_01_embedding_load.py
if [ $? -ne 0 ]; then
    echo "❌ Test 01 Failed!"
    exit 1
fi

echo ""
echo "---------------------------------------------------"
echo "[TEST 02] Reranker Model (FP16 Sequential)"
$PYTHON_EXEC test_02_reranker_load.py
if [ $? -ne 0 ]; then
    echo "❌ Test 02 Failed!"
    exit 1
fi

echo ""
echo "---------------------------------------------------"
echo "[TEST 03] Synthesis Model (AgentCPM-Report-8B)"
$PYTHON_EXEC test_03_synthesis_load.py
if [ $? -ne 0 ]; then
    echo "❌ Test 03 Failed!"
    exit 1
fi

echo ""
echo "✅ ALL INDIVIDUAL TESTS PASSED."
echo "Now running full pipeline integration..."
$PYTHON_EXEC test_pipeline.py
