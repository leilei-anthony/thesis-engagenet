"""Set-up run once in each worker process before it takes its first unit."""


def init_torch(threads):
    """Training workers: deterministic torch on the CPU with a fixed thread count, and a
    cache for feature stores that the worker's units share."""
    import torch

    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(int(threads))
    return {"cache": {}}


def init_plain():
    return {"cache": {}}
