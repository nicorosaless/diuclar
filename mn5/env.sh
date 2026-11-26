# Shared settings for MN5 jobs (sourced by the sbatch scripts).
export WORK=/gpfs/scratch/$MN5_ACCOUNT/$USER/gencat
export IMG=/apps/ACC/VLLM/EXAMPLES/SINGULARITY/IMAGES/vllm-v0.27.0.sif
export TEACHER=/apps/ACC/NIM/LLAMA-3.3-NEMOTRON-SUPER-49B-V1/models-repo
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1
export HF_HOME=$WORK/hf PYTHONPATH=$WORK/repo:$WORK/pylib
module load singularity >/dev/null 2>&1
run() { singularity exec --nv -B /gpfs -B /apps "$IMG" "$@"; }
wait_server() {  # wait_server <port> <pid>: until /health answers, or fail if the server died
  for i in $(seq 1 240); do
    curl -sf "http://localhost:$1/health" >/dev/null && return 0
    kill -0 "$2" 2>/dev/null || return 1
    sleep 10
  done
  return 1
}
