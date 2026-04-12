#!/bin/bash
echo "=== SYSTEM VERIFICATION SUITE ==="

PYTHON_EXEC="/home/siya/miniconda3/envs/velli/bin/python"

# 1. CORE LOGIC TESTS
echo ""
echo "[TEST 04] Retrieval Logic (Vector Database)"
$PYTHON_EXEC test_04_retrieval_logic.py
if [ $? -ne 0 ]; then
    echo "❌ CRITICAL FAILURE: Retrieval Logic is broken. Aborting."
    exit 1
fi

# 2. MODEL LOADING TESTS (Heavy)
echo ""
echo "[TEST 03] Expert Model Load (Synthesis)"
$PYTHON_EXEC test_03_synthesis_load.py
if [ $? -ne 0 ]; then
    echo "❌ CRITICAL FAILURE: Synthesis Model failed to load. Aborting."
    exit 1
fi

echo ""
echo "✅ ALL SYSTEMS GO. Ready for Pipeline."
