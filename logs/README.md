# Logs

SLURM runtime logs are not committed to Git because they are generated per
execution and depend on the Deucalion job ID.

This directory is used for logs such as:

```text
sanity_<jobid>.out
sanity_<jobid>.err
bench_<jobid>.out
bench_<jobid>.err
bench_x86_<jobid>.out
bench_x86_<jobid>.err
build_llama_x86_<jobid>.out
build_llama_x86_<jobid>.err