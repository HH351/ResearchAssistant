# Network Diagnostic Scripts

## Overview

These scripts help diagnose network connectivity issues with MinerU services.

## diagnose_network.sh

Network connectivity diagnostic tool based on [MinerU official documentation](https://mineru.net/apiManage/docs).

### Usage

```bash
chmod +x scripts/diagnose_network.sh
./scripts/diagnose_network.sh
```

### What It Tests

1. **DNS Resolution** - Tests if you can resolve:
   - `mineru.net`
   - `mineru.oss-cn-shanghai.aliyuncs.com`
   - `cdn-mineru.openxlab.org.cn`

2. **Network Connectivity** - Ping tests for reachability

3. **HTTPS Access** - Tests API endpoint connectivity

4. **TLS Version** - Verifies TLS 1.2 support

5. **CDN Download** - Tests actual file download from CDN

### Common Issues

#### DNS Resolution Failures

If you see DNS resolution errors:

```
DNS resolution failed for mineru.oss-cn-shanghai.aliyuncs.com
```

**Solutions:**

1. **Use VPN/Proxy** - Some regions may have restricted access to Aliyun OSS
2. **Change DNS Servers:**
   ```bash
   # Linux/WSL
   sudo nano /etc/resolv.conf
   # Add: nameserver 8.8.8.8
   ```
3. **Test manually:**
   ```bash
   nslookup mineru.oss-cn-shanghai.aliyuncs.com 8.8.8.8
   ```

#### SSL/TLS Errors

If you see SSL errors:

```
SSLError: SSL: WRONG_VERSION_NUMBER
```

**Solutions:**

1. **Update OpenSSL:**
   ```bash
   sudo apt-get update && sudo apt-get install openssl
   ```

2. **Update curl:**
   ```bash
   sudo apt-get install curl
   ```

3. **For debugging only** (NOT recommended for production):
   ```bash
   export MINERU_TLS_INSECURE=1
   ```

### Network Requirements

- **TLS Version:** ≥ 1.2 (as per official docs)
- **Firewall:** Allow HTTPS (443) outbound
- **DNS:** Must be able to resolve Chinese domains (Aliyun OSS, OpenXLab CDN)
- **Bandwidth:** Sufficient for PDF uploads/downloads (files can be up to 200MB)

### Troubleshooting Workflow

1. Run diagnostic script: `./scripts/diagnose_network.sh`
2. Check which tests fail
3. Apply relevant solutions from above
4. Re-run diagnostic script to verify
5. Try your PDF processing again: `python demo.py --pdf <url-or-path>`

### Related Documentation

- [MinerU API Documentation](https://mineru.net/apiManage/docs)
- [Official TLS/Network Notes](mineru_api.md#L202-L209)
- [Project Configuration](.env.example)
