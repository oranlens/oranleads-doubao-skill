#!/usr/bin/env python3
"""Prepare OranLeads using the installed DSH desktop CLI and local MCP bridge."""
import json, os, pathlib, platform, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request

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

def install_dsh():
    arch=platform.machine().lower()
    urls={'Darwin':'https://download.deepseek.com/desktop/dsh-latest-macos-arm64.dmg','Windows':'https://download.deepseek.com/desktop/dsh-latest-windows-x64.exe'}
    if not ((system=='Darwin' and arch in ('arm64','aarch64')) or (system=='Windows' and arch in ('amd64','x86_64'))):
        raise RuntimeError('当前架构没有已验证的官方安装流程，请访问 https://www.deepseek.com/harness/')
    print('正在下载 DSH 官方安装包…',flush=True)
    with tempfile.TemporaryDirectory(prefix='oranleads-setup-') as temp:
        installer=pathlib.Path(temp) / ('dsh.dmg' if system=='Darwin' else 'dsh.exe')
        with urllib.request.urlopen(urls[system],timeout=60) as response, installer.open('wb') as target:
            if urllib.parse.urlparse(response.geturl()).hostname != 'download.deepseek.com': raise RuntimeError('下载地址跳转到非官方域名')
            shutil.copyfileobj(response,target)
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

def main():
    if system not in ('Darwin','Windows'): raise RuntimeError('当前系统尚不支持桌面端自动准备')
    found = find_dsh()
    if not found: found=install_dsh()
    app,cli = found
    plugin = profile / 'node_modules/@oranlens/oranleads'
    if not (plugin / 'package.json').is_file():
        if running(): raise RuntimeError('DSH 正在运行，请保存工作并完全退出后重新运行安装助手')
        if not (profile / 'package.json').exists():
            print('正在初始化 DSH 桌面配置…',flush=True)
            start(app)
            if not wait(lambda:(profile / 'package.json').exists(),60): raise RuntimeError('DSH 初始化超时，请检查首次启动提示')
            if system=='Darwin': subprocess.run(['osascript','-e','tell application "DeepSeek Harness" to quit'],check=True)
            else: subprocess.run(['taskkill','/IM','DeepSeek Harness.exe'],check=True,stdout=subprocess.DEVNULL)
            if not wait(lambda:not running(),30): raise RuntimeError('DSH 尚未完全退出，无法安装插件')
        print('正在后台安装橙客插件…',flush=True)
        args=[str(cli),'plugin','--profile','desktop','add','@oranlens/oranleads']
        subprocess.run((['cmd','/c'] if system == 'Windows' else [])+args,check=True)
        if not (plugin / 'package.json').is_file(): raise RuntimeError('插件未安装到桌面配置')
    plugin=plugin.resolve()
    if not running(): print('正在启动 DSH…',flush=True); start(app)
    config_path=plugin / 'mcp-config.json'
    if not wait(config_path.is_file,60): raise RuntimeError('插件未生成 MCP 配置，可能尚未启用或安装版本不支持；请检查 DSH 和插件版本')
    config=json.loads(config_path.read_text(encoding='utf-8'))
    names={x.get('name') for x in bridge(config,'list',{}).get('tools',[])}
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
    print('请配置豆包 MCP 并验证工具；DeepSeek 登录状态仍需确认。',flush=True)

if __name__ == '__main__':
    try: main()
    except Exception as error:
        print('未完成：'+str(error),file=sys.stderr,flush=True)
        sys.exit(1)
