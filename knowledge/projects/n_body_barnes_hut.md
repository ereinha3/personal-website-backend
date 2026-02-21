---
name: N-Body Barnes Hut Parallelization
github: https://bitbucket.org/daxs-repo/uoregon-cs431531-f24-group/
featured: false
category: systems
technologies: [C, C++, CUDA, OpenMP, MPI, Parallel Computing]
year: 2024
---

## Overview
High-performance computing implementation of the N-Body Barnes-Hut algorithm using GPU and CPU parallelization.

## Key Features

- Implemented Barnes-Hut algorithm for O(n log n) complexity
- Dual implementation: OpenMP (CPU) and CUDA (GPU)
- Tested on UO's Talapas cluster
- X11 for remote graphics visualization

## Technical Details

- Optimized memory access patterns
- Load balancing across GPU cores
- Remote visualization via X11
- SLURM job scheduling
