#!/bin/bash
# MinerU Network Connectivity Diagnostic Script
# Based on official documentation: https://mineru.net/apiManage/docs

set -e

echo "======================================"
echo "MinerU Network Diagnostic Tool"
echo "======================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Test 1: DNS Resolution
echo "Test 1: DNS Resolution"
echo "----------------------"

hosts=(
    "mineru.net"
    "mineru.oss-cn-shanghai.aliyuncs.com"
    "cdn-mineru.openxlab.org.cn"
)

for host in "${hosts[@]}"; do
    echo -n "Testing DNS for $host... "
    if nslookup "$host" > /dev/null 2>&1 || host "$host" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ OK${NC}"
    else
        echo -e "${RED}✗ FAILED${NC}"
        echo -e "${YELLOW}Suggestion: Try changing DNS servers (e.g., 8.8.8.8, 1.1.1.1)${NC}"
    fi
done

echo ""

# Test 2: Network Connectivity (ping)
echo "Test 2: Network Connectivity (ICMP)"
echo "------------------------------------"

for host in "${hosts[@]}"; do
    echo -n "Pinging $host... "
    if ping -c 3 -W 5 "$host" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ OK${NC}"
    else
        echo -e "${YELLOW}⚠ No response (may be blocked by firewall)${NC}"
    fi
done

echo ""

# Test 3: HTTPS Connectivity
echo "Test 3: HTTPS Connectivity"
echo "--------------------------"

echo -n "Testing API endpoint (https://mineru.net/api/v4)... "
if curl -s --connect-timeout 10 --tlsv1.2 "https://mineru.net/api/v4" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ OK${NC}"
else
    echo -e "${RED}✗ FAILED${NC}"
    echo -e "${YELLOW}Suggestion: Check firewall or proxy settings${NC}"
fi

echo ""

# Test 4: TLS Version
echo "Test 4: TLS Version Check"
echo "-------------------------"

echo -n "Testing TLS 1.2 support... "
if curl -v --tlsv1.2 --max-time 10 "https://mineru.net" 2>&1 | grep -q "TLSv1.2"; then
    echo -e "${GREEN}✓ OK (TLS 1.2 supported)${NC}"
else
    echo -e "${YELLOW}⚠ TLS 1.2 may not be available${NC}"
    echo -e "${YELLOW}Suggestion: Update OpenSSL or curl${NC}"
fi

echo ""

# Test 5: CDN Download Test
echo "Test 5: CDN Download Test"
echo "-------------------------"

test_url="https://cdn-mineru.openxlab.org.cn/demo/example.pdf"
echo "Testing download from: $test_url"
echo -n "Downloading test file... "

if curl -v --tlsv1.2 --connect-timeout 30 --max-time 60 -o /tmp/mineru_test.pdf "$test_url" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ OK${NC}"
    file_size=$(ls -lh /tmp/mineru_test.pdf | awk '{print $5}')
    echo "Downloaded file size: $file_size"
    rm -f /tmp/mineru_test.pdf
else
    echo -e "${RED}✗ FAILED${NC}"
    echo -e "${YELLOW}Suggestion: Check if CDN is accessible from your location${NC}"
    echo -e "${YELLOW}You may need to use a VPN or proxy${NC}"
fi

echo ""

# Summary
echo "======================================"
echo "Diagnostic Summary"
echo "======================================"
echo ""
echo "If you see failures above, try the following:"
echo ""
echo "1. Network Configuration:"
echo "   - Use a VPN or proxy if accessing from restricted networks"
echo "   - Change DNS servers: sudo echo 'nameserver 8.8.8.8' > /etc/resolv.conf"
echo ""
echo "2. System Configuration:"
echo "   - Update curl: sudo apt-get update && sudo apt-get install curl"
echo "   - Update OpenSSL: sudo apt-get install openssl"
echo ""
echo "3. Environment Variables (for debugging only):"
echo "   export MINERU_TLS_INSECURE=1  # Skip SSL verification (NOT recommended)"
echo ""
echo "4. Manual Testing:"
echo "   curl -v --tlsv1.2 https://mineru.net/api/v4"
echo "   curl -v --tlsv1.2 https://cdn-mineru.openxlab.org.cn/demo/example.pdf"
echo ""
echo "For more help, see: https://mineru.net/apiManage/docs"
echo ""
