"""Install / stop / update a user-level macOS LaunchAgent. No network and no admin privileges."""
import argparse
import http.client
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
NAME = 'local.unknownunknowns.discovery'
DOMAIN = 'gui/'+str(os.getuid())
FOLDER = HOME/'Library/Application Support/UnknownUnknowns'
PLIST = HOME/'Library/LaunchAgents'/(NAME+'.plist')
FILES = ['app.py','store.py','jobs.py','reporting.py','models.py','catalog.py','feeds.py','engine.py','channels.py','adapters.py','identity.py','lexicon.py','subscriptions.py','curriculum.py','insights.py','signals.py',
         'context_import.py','context_formats.py','context_store.py','context_browser.py','context_discovery.py']
MARK = '.managed-by-unknown-unknowns'


def command(*args,check=False):
    return subprocess.run(['/bin/launchctl',*args],capture_output=True,text=True,check=check)


def stop():
    status = command('print',DOMAIN+'/'+NAME)
    if status.returncode==0:
        command('bootout',DOMAIN+'/'+NAME,check=True)
        time.sleep(.8)


def _configuration(target):
    if PLIST.exists():
        previous=PLIST.read_bytes()
        config=plistlib.loads(previous)
        args=config.get("ProgramArguments",[])
        if (config.get("Label")!=NAME or not args or str(target/'app.py') not in args or "serve" not in args):
            raise SystemExit("现有服务配置不属于这个程序，未覆盖")
        if not Path(args[0]).is_file():
            args[0]=str(Path(sys.executable).resolve())
        return config,previous
    config = dict(Label=NAME,ProgramArguments=[str(Path(sys.executable).resolve()),'-u',str(target/'app.py'),'serve'],
                  RunAtLoad=True,KeepAlive=True,ThrottleInterval=30,WorkingDirectory=str(target),
                  StandardOutPath=str(FOLDER/'service.log'),StandardErrorPath=str(FOLDER/'error.log'),
                  EnvironmentVariables=dict(UU_DATA=str(FOLDER/'data'),PYTHONUTF8='1'))
    return config,None


def _local_status(port,contexts=False):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=6)
    try:
        if contexts:
            conn.request('POST','/api/context/status',b'{}',headers={
                'X-UU-Context':'local-v1','Content-Type':'application/json'})
        else:
            conn.request('GET','/api/state')
        response=conn.getresponse()
        if response.status!=200:
            raise RuntimeError("本机服务未通过运行检查")
        payload=json.loads(response.read())
        return payload if contexts else payload['status']
    finally:
        conn.close()


def _ready(port):
    deadline=time.monotonic()+30
    while True:
        try:
            _local_status(port)
            _local_status(port,True)
            return
        except (OSError,http.client.HTTPException,RuntimeError,ValueError,KeyError):
            if time.monotonic()>=deadline:
                raise RuntimeError("工作台未通过启动检查") from None
            time.sleep(.25)


def _write_plist(body):
    PLIST.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=PLIST.parent,delete=False) as handle:
        handle.write(body)
        name=handle.name
    os.replace(name,PLIST)


def install():
    target = FOLDER/'app'
    if target.is_symlink() or (target.exists() and not (target/MARK).is_file()):
        raise SystemExit('已有非本工具管理的应用目录，未覆盖')
    config,previous=_configuration(target)
    arguments=config["ProgramArguments"]
    port=int(arguments[arguments.index('--port')+1]) if '--port' in arguments else 8765
    running=command('print',DOMAIN+'/'+NAME).returncode==0
    if running and (not previous or not target.is_dir()):
        raise SystemExit("运行中的服务没有对应的受管程序和启动配置，未停止它")
    stage = FOLDER/'app-next'
    if stage.exists():
        raise SystemExit('检测到未完成的安装目录，请检查 '+str(stage))
    stage.mkdir(parents=True)
    (stage/MARK).touch()
    try:
        for name in FILES:
            shutil.copyfile(ROOT/name,stage/name)
        shutil.copytree(ROOT/'static',stage/'static')
        with tempfile.TemporaryDirectory(prefix="uu-install-") as isolated:
            subprocess.run([arguments[0],'-B','-c',
                'import app,engine,store,context_store,context_discovery; assert engine.catalog(); '
                'store.init(); assert not context_store.overview()["totals"]["messages"]'],
                env={**os.environ,"UU_DATA":isolated,"PYTHONPATH":str(stage)},cwd=stage,check=True)
        if running:
            if _local_status(port)['running']:
                raise SystemExit("后台任务正在运行，请等任务结束后再升级")
            if (target/'context_import.py').is_file() and _local_status(port,True)['busy']:
                raise SystemExit("请先完成或取消个人上下文预览，再升级程序")
    except BaseException:
        shutil.rmtree(stage)
        raise
    # Replace only managed program files. Retain the previous version for recovery.
    suffix=time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]
    old=FOLDER/'versions'/suffix
    changed=not previous or config!=plistlib.loads(previous)
    switched=started=False
    try:
        if target.exists():
            old.parent.mkdir(exist_ok=True,mode=0o700)
        if running:
            stop()
        if target.exists():
            target.rename(old)
        stage.rename(target)
        switched=True
        if changed:
            _write_plist(plistlib.dumps(config))
        if not previous:
            command('enable',DOMAIN+'/'+NAME,check=True)
        command('bootstrap',DOMAIN,str(PLIST),check=True)
        started=True
        _ready(port)
    except BaseException:
        if started:
            stop()
        if switched:
            target.rename(stage)
        if old.exists():
            old.rename(target)
        if changed and switched:
            if previous:
                _write_plist(previous)
            else:
                PLIST.unlink(missing_ok=True)
        if running and command('print',DOMAIN+'/'+NAME).returncode!=0:
            command('bootstrap',DOMAIN,str(PLIST),check=True)
        if stage.exists():
            shutil.rmtree(stage)
        raise
    if old.exists():
        print('原程序已保留在',old)
    print('已安装并启动',PLIST)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['install','stop','start','status','uninstall'])
    args=parser.parse_args()
    if args.action=='install':
        install()
    elif args.action in ('stop','uninstall'):
        stop()
        if args.action=='uninstall':
            PLIST.unlink(missing_ok=True)
            print('已移除自动启动，数据库及程序副本保留在',FOLDER)
    elif args.action=='start':
        command('bootstrap',DOMAIN,str(PLIST),check=True)
    else:
        result=command('print',DOMAIN+'/'+NAME)
        print(result.stdout if result.returncode==0 else '当前没有运行')
