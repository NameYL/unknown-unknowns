"""Install / stop / update a user-level macOS LaunchAgent. No network and no admin privileges."""
import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
NAME = 'local.unknownunknowns.discovery'
DOMAIN = 'gui/'+str(os.getuid())
FOLDER = HOME/'Library/Application Support/UnknownUnknowns'
PLIST = HOME/'Library/LaunchAgents'/(NAME+'.plist')
FILES = ['app.py','store.py','jobs.py','reporting.py','models.py','catalog.py','feeds.py','engine.py','channels.py','adapters.py','identity.py','lexicon.py','subscriptions.py','curriculum.py','insights.py','signals.py']
MARK = '.managed-by-unknown-unknowns'


def command(*args,check=False):
    return subprocess.run(['/bin/launchctl',*args],capture_output=True,text=True,check=check)


def stop():
    status = command('print',DOMAIN+'/'+NAME)
    if status.returncode==0:
        command('bootout',DOMAIN+'/'+NAME,check=True)
        time.sleep(.8)


def install():
    target = FOLDER/'app'
    if target.exists() and not (target/MARK).exists():
        raise SystemExit('已有非本工具管理的应用目录，未覆盖')
    stage = FOLDER/'app-next'
    if stage.exists():
        raise SystemExit('检测到未完成的安装目录，请检查 '+str(stage))
    stage.mkdir(parents=True)
    (stage/MARK).touch()
    try:
        for name in FILES:
            shutil.copyfile(ROOT/name,stage/name)
        shutil.copytree(ROOT/'static',stage/'static')
        subprocess.run([sys.executable,'-c','import app,engine,feeds,catalog; assert engine.catalog()'],
                       cwd=stage,check=True)
    except BaseException:
        shutil.rmtree(stage)
        raise
    stop()
    if target.exists():
        shutil.rmtree(target)
    stage.rename(target)
    PLIST.parent.mkdir(parents=True,exist_ok=True)
    config = dict(Label=NAME,ProgramArguments=[str(Path(sys.executable).resolve()),'-u',str(target/'app.py'),'serve'],
                  RunAtLoad=True,KeepAlive=True,ThrottleInterval=30,WorkingDirectory=str(target),
                  StandardOutPath=str(FOLDER/'service.log'),StandardErrorPath=str(FOLDER/'error.log'),
                  EnvironmentVariables=dict(UU_DATA=str(FOLDER/'data'),PYTHONUTF8='1'))
    PLIST.write_bytes(plistlib.dumps(config))
    PLIST.chmod(0o600)
    command('enable',DOMAIN+'/'+NAME,check=True)
    command('bootstrap',DOMAIN,str(PLIST),check=True)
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
