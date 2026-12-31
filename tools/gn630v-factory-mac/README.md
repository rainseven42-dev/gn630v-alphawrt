# Factory MAC candidate validation helpers

The Python test is an independent synthetic model, not an execution of the kernel C patch. Run on a Linux host with Python 3 and awk:

```sh
python3 tools/gn630v-factory-mac/test_env_model.py
```

The shell script is a read-only environment CRC checker that requires `od`. On the tested AlphaWRT routers, `od` was absent and the actual field CRC check used BusyBox hexdump and AWK instead. Do not use the host script unchanged on a router lacking its dependencies. Both live checks passed; the candidate firmware itself has not been compiled or hardware-tested. Do not publish raw bootloader contents.
