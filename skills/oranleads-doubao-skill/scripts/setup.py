#!/usr/bin/env python3
"""Prepare OranLeads using the installed DSH desktop CLI and local MCP bridge."""
import urllib.error
import json, os, pathlib, platform, re, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request

home = pathlib.Path.home()
system = platform.system()
root = pathlib.Path(os.environ.get('DSH_HOME') or home / '.dsh')
profile = root / 'profiles' / 'desktop'

def wait(test, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        result = test()
        if result: return result
        time.sleep(1)
    return None

def find_dsh():
    if system == 'Darwin':
        for app in (home / 'Applications/DeepSeek Harness.app', pathlib.Path('/Applications/DeepSeek Harness.app')):
            cli = app / 'Contents/Resources/runtime/cli/bin/dsh'
            if cli.is_file(): return app, cli
    elif system == 'Windows':
        for base in (os.environ.get('LOCALAPPDATA'), os.environ.get('PROGRAMFILES')):
            if not base: continue
            for app in (pathlib.Path(base) / 'Programs/DeepSeek Harness', pathlib.Path(base) / 'DeepSeek Harness'):
                cli = app / 'resources/runtime/cli/bin/dsh.cmd'
                if cli.is_file() and (app / 'DeepSeek Harness.exe').is_file(): return app, cli
    return None

def find_curl():
    return shutil.which('curl.exe' if system == 'Windows' else 'curl') or shutil.which('curl')

def http_get_json(url, timeout=20):
    curl = find_curl()
    if curl:
        result = subprocess.run(
            [curl, '--fail', '--silent', '--show-error', '--location', '--retry', '3', '--retry-delay', '2',
             '--connect-timeout', '15', '--max-time', str(timeout),
             '-H', 'Accept: application/json', '-H', 'User-Agent: OranLeads-Setup/1', url],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        if result.returncode == 0 and result.stdout.strip():
            return json.loads(result.stdout)
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={'Accept':'application/json','User-Agent':'OranLeads-Setup/1'})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except Exception as err:
            last_error = err
            if attempt < 2: time.sleep(2 * (attempt + 1))
    raise last_error

def download_file(url, target, expected_host=None):
    curl = find_curl()
    if curl:
        result = subprocess.run(
            [curl, '--fail', '--location', '--retry', '3', '--retry-delay', '2',
             '--connect-timeout', '15', '-C', '-', '-w', '\n%{url_effective}', '-o', str(target), url],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        if result.returncode == 0 and target.is_file():
            final_url = (result.stdout.strip().splitlines() or [url])[-1].strip()
            if expected_host and urllib.parse.urlparse(final_url).hostname != expected_host:
                target.unlink(missing_ok=True)
                raise RuntimeError('下载地址跳转到非官方域名')
            return
        target.unlink(missing_ok=True)
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as response, target.open('wb') as out:
                if expected_host and urllib.parse.urlparse(response.geturl()).hostname != expected_host:
                    raise RuntimeError('下载地址跳转到非官方域名')
                shutil.copyfileobj(response, out)
            return
        except RuntimeError:
            raise
        except Exception as err:
            last_error = err
            target.unlink(missing_ok=True)
            if attempt < 2: time.sleep(2 * (attempt + 1))
    raise last_error

def install_dsh():
    arch=platform.machine().lower()
    urls={'Darwin':'https://download.deepseek.com/desktop/dsh-latest-macos-arm64.dmg','Windows':'https://download.deepseek.com/desktop/dsh-latest-windows-x64.exe'}
    if not ((system=='Darwin' and arch in ('arm64','aarch64')) or (system=='Windows' and arch in ('amd64','x86_64'))):
        raise RuntimeError('当前架构没有已验证的官方安装流程，请访问 https://www.deepseek.com/harness/')
    print('正在下载 DSH 官方安装包…',flush=True)
    with tempfile.TemporaryDirectory(prefix='oranleads-setup-') as temp:
        installer=pathlib.Path(temp) / ('dsh.dmg' if system=='Darwin' else 'dsh.exe')
        download_file(urls[system], installer, expected_host='download.deepseek.com')
        if system=='Darwin':
            mount=pathlib.Path(temp)/'mount'; mount.mkdir()
            subprocess.run(['/usr/bin/hdiutil','attach',str(installer),'-nobrowse','-readonly','-mountpoint',str(mount)],check=True,stdout=subprocess.DEVNULL)
            try:
                source=mount/'DeepSeek Harness.app'
                subprocess.run(['/usr/sbin/spctl','--assess','--type','execute',str(source)],check=True)
                target=home/'Applications/DeepSeek Harness.app'; target.parent.mkdir(exist_ok=True)
                if target.exists(): raise RuntimeError('目标位置已有 DSH，请检查现有安装')
                subprocess.run(['/usr/bin/ditto',str(source),str(target)],check=True)
            finally: subprocess.run(['/usr/bin/hdiutil','detach',str(mount),'-quiet'],check=False)
        else:
            script="$s=Get-AuthenticodeSignature -LiteralPath $env:OL_SETUP_FILE; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'DeepSeek|深度求索') { exit 1 }"
            subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',script],env={**os.environ,'OL_SETUP_FILE':str(installer)},check=True)
            subprocess.run([str(installer),'/S'],check=True)
    found=wait(find_dsh,30)
    if not found: raise RuntimeError('安装程序已结束，但未找到 DSH，请检查系统提示')
    return found

def running():
    if system == 'Darwin': return subprocess.run(['pgrep','-x','DeepSeek Harness'],stdout=subprocess.DEVNULL).returncode == 0
    result = subprocess.run(['tasklist','/FI','IMAGENAME eq DeepSeek Harness.exe','/NH'],capture_output=True,text=True)
    return 'deepseek harness.exe' in result.stdout.lower()

def start(app):
    if system == 'Darwin': subprocess.run(['open','-g','-a',str(app)],check=True)
    else: subprocess.Popen([str(app / 'DeepSeek Harness.exe')],close_fds=True)

def bridge(config, op, data):
    token = config['mcpServers']['oranleads']['env']['ORANLEADS_MCP_TOKEN']
    endpoint = json.loads((root / 'oranleads/mcp/endpoint.json').read_text(encoding='utf-8'))
    port = endpoint.get('port')
    if endpoint.get('version') != 1 or not isinstance(port,int) or not 1 <= port <= 65535: raise RuntimeError('MCP 端点格式无效')
    req = urllib.request.Request(f'http://127.0.0.1:{port}/{op}',data=json.dumps(data).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=15) as res: value = json.load(res)
    if value.get('error'): raise RuntimeError(value['error'].get('message','MCP 调用失败'))
    return value

MIN_VERSION = (1, 1, 7)

def supported_version(version):
    match = re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?', str(version))
    if not match: raise RuntimeError('橙客版本格式无效，无法判断是否需要升级')
    numbers = tuple(map(int, match.group(1, 2, 3)))
    return numbers > MIN_VERSION or (numbers == MIN_VERSION and match.group(4) is None)

def installed_version(plugin):
    manifest = json.loads((plugin / 'package.json').read_text(encoding='utf-8'))
    if manifest.get('name') != '@oranlens/oranleads': raise RuntimeError('桌面配置中的橙客包名称不匹配')
    return manifest.get('version')

def local_dependency():
    manifest = profile / 'package.json'
    if not manifest.is_file(): return False
    data = json.loads(manifest.read_text(encoding='utf-8'))
    spec = data.get('dependencies', {}).get('@oranlens/oranleads', '')
    return isinstance(spec, str) and (spec.startswith(('link:', 'file:', 'workspace:')) or spec.startswith(('/', './', '../')))

def latest_version():
    metadata = http_get_json('https://registry.npmjs.org/@oranlens%2foranleads/latest', timeout=20)
    if metadata.get('name') != '@oranlens/oranleads': raise RuntimeError('npm 返回的橙客包名称不匹配')
    version=metadata.get('version')
    if not supported_version(version): raise RuntimeError(f'npm 最新正式版本为 {version}，尚未达到 1.1.7，暂不能安装或升级')
    return version

def wait_for_bridge(config_path):
    # A previous launch can leave the config on disk before the new host is listening.
    def probe():
        try:
            config = json.loads(config_path.read_text(encoding='utf-8'))
            tools = bridge(config, 'list', {}).get('tools', [])
            return config, {tool.get('name') for tool in tools}
        except (FileNotFoundError, ConnectionError, TimeoutError, json.JSONDecodeError):
            return None
        except urllib.error.HTTPError:
            raise
        except urllib.error.URLError:
            return None
    result = wait(probe, 60)
    if not result: raise RuntimeError('等待橙客 MCP 超时，请检查 DSH、插件版本和 MCP 开关')
    return result

def main():
    if system not in ('Darwin','Windows'): raise RuntimeError('当前系统尚不支持桌面端自动准备')
    found = find_dsh()
    if not found: found=install_dsh()
    app,cli = found
    plugin = profile / 'node_modules/@oranlens/oranleads'
    installed = (plugin / 'package.json').is_file()
    version = installed_version(plugin) if installed else None
    if installed:
        print('已安装橙客版本：'+str(version),flush=True)
    if not installed or not supported_version(version):
        if local_dependency(): raise RuntimeError('当前橙客是本地开发链接且缺失或版本低于 1.1.7；为保留本地改动，请先更新开发版本')
        latest = latest_version()
        if running(): raise RuntimeError('橙客需要安装或升级到 '+latest+'；DSH 正在运行，请保存工作并完全退出后重新运行安装助手')
        if not (profile / 'package.json').exists():
            print('正在初始化 DSH 桌面配置…',flush=True)
            start(app)
            if not wait(lambda:(profile / 'package.json').exists(),60): raise RuntimeError('DSH 初始化超时，请检查首次启动提示')
            if system=='Darwin': subprocess.run(['osascript','-e','tell application "DeepSeek Harness" to quit'],check=True)
            else: subprocess.run(['taskkill','/IM','DeepSeek Harness.exe'],check=True,stdout=subprocess.DEVNULL)
            if not wait(lambda:not running(),30): raise RuntimeError('DSH 尚未完全退出，无法安装插件')
        print(('正在升级' if installed else '正在安装')+'橙客插件至 '+latest+'…',flush=True)
        args=[str(cli),'plugin','--profile','desktop','add','@oranlens/oranleads@'+latest]
        subprocess.run((['cmd','/c'] if system == 'Windows' else [])+args,check=True)
        if not (plugin / 'package.json').is_file(): raise RuntimeError('插件未安装到桌面配置')
        version=installed_version(plugin)
        if version != latest or not supported_version(version): raise RuntimeError('安装后橙客版本不符合预期，请检查 DSH 插件配置')
        print('橙客版本已验证：'+version,flush=True)
    plugin=plugin.resolve()
    if not running(): print('正在启动 DSH…',flush=True); start(app)
    config_path=plugin / 'mcp-config.json'
    config, names = wait_for_bridge(config_path)
    if not {'oranleads_get_license_status','oranleads_activate_license'}.issubset(names):
        print('当前连接未提供完整的会员工具，请检查插件版本和权限；可在橙客本地激活。',flush=True)
    if not {'oranleads_browser_status','oranleads_browser_prepare'}.issubset(names): raise RuntimeError('当前插件不支持后台浏览器安装，请更新到支持的版本')
    def status(): return bridge(config,'prepare',{'name':'oranleads_browser_status','args':{}}).get('value',{})
    state=status()
    if not state.get('ready') and not state.get('installing'):
        response=bridge(config,'prepare',{'name':'oranleads_browser_prepare','args':{}})
        if response.get('ticket'): raise RuntimeError('当前 MCP 连接需要交互确认，无法后台安装浏览器')
    print('正在检查采集浏览器…',flush=True)
    end=time.monotonic()+660
    while time.monotonic()<end:
        state=status()
        if state.get('ready'): break
        if state.get('error') and not state.get('installing'): raise RuntimeError('浏览器安装失败：'+str(state['error']))
        time.sleep(2)
    else: raise RuntimeError('采集浏览器安装超时')
    print('采集浏览器已就绪。插件目录：'+str(plugin),flush=True)
    print('请配置豆包 MCP 并验证工具，然后根据用户选择准备 DeepSeek 或豆包 CLI 账号。',flush=True)

if __name__ == '__main__':
    try: main()
    except Exception as error:
        print('未完成：'+str(error),file=sys.stderr,flush=True)
        sys.exit(1)
