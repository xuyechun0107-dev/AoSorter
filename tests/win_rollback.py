"""Compile a deliberately failing, isolated test payload. No production signing keys."""
from pathlib import Path
import os, sys, tempfile, subprocess, shutil, time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from make_setup import build

project=Path(__file__).resolve().parents[1]
csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
with tempfile.TemporaryDirectory(dir=project,prefix='rollback-') as name:
    root=Path(name).resolve()
    local=root/'local'
    app=local/'Programs/AoSorter'
    app.mkdir(parents=True)
    (app/'.aosorter-install').write_text('0.0.40')
    candidate=root/'failed-candidate'
    candidate.mkdir()
    runtime=root/'build'
    runtime.mkdir()
    shutil.copyfile(project/'build/AoSorter.ico',runtime/'AoSorter.ico')
    for folder,version,code in ((app,'0.0.40','System.IO.File.WriteAllText("restored.txt","OK");return 0;'),
                                (candidate,'0.0.41','return 23;')):
        stub=root/'stub.cs'
        stub.write_text('[assembly:System.Reflection.AssemblyFileVersion("'+version+'.0")]\n'
                        '[assembly:System.Reflection.AssemblyInformationalVersion("'+version+'")]\n'
                        'class Stub {static int Main(){'+code+'}}')
        subprocess.run([str(csc),'/nologo','/target:winexe','/out:'+str(folder/'AoSorter.exe'),str(stub)],check=True)
    old=(app/'AoSorter.exe').read_bytes()
    src=(project/'Setup.cs').read_text('utf8')
    # Replace only the modal error display to allow unattended testing.
    start=src.index('if(!quiet)MessageBox.Show("请检查')
    end=src.index(';',start)
    (root/'Setup.cs').write_text(src[:start]+'File.WriteAllText("error.txt",ex.Message)'+src[end:],encoding='utf8')
    os.chdir(root)
    try:
        setup=root/'rollback-test.exe'
        build(candidate,setup,'0.0.41',runtime/'setup')
        env=dict(os.environ,LOCALAPPDATA=str(local),APPDATA=str(root/'roaming'))
        with subprocess.Popen([sys.executable,'-I','-c','import time;time.sleep(0.3)']) as prev:
            rc=subprocess.run([str(setup),'--update',str(prev.pid)],env=env,timeout=40).returncode
        for _ in range(100):
            if (app/'restored.txt').exists():break
            time.sleep(.1)
        assert rc==1 and '已保留原版本' in (root/'error.txt').read_text('utf8')
        assert (app/'restored.txt').read_text()=='OK'
        assert (app/'AoSorter.exe').read_bytes()==old
        assert (app/'.aosorter-install').read_text()=='0.0.40'
        assert len(list(app.parent.glob('AoSorter-failed-*')))==1
        print('PASS candidate failed startup, previous files restored and relaunched')
    finally:
        os.chdir(project)
