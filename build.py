"""Build the patched native UI + its engine, stage a portable copy, run GUI acceptance, ZIP on success."""
from pathlib import Path
import argparse, hashlib, os, shutil, subprocess as sp, sys, tempfile, zipfile
from smoke import check_gui
PIN='a9d8e1e8bd44e1d4d4d605759ef8e99ad3446a36'
HERE=Path(__file__).resolve().parent
def cmd(*a,cwd=None,env=None):
    sp.run(list(map(str,a)),cwd=cwd,env=env,check=True)
def prepare(src):
    actual=sp.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip()
    if actual!=PIN: raise RuntimeError('Unexpected Ladybird revision: '+actual)
    patch=HERE/'portable.patch'
    if sp.run(['git','apply','--reverse','--check',str(patch)],cwd=src,capture_output=True).returncode:
        cmd('git','apply','--check',patch,cwd=src); cmd('git','apply',patch,cwd=src)
def find_crt(env):
    # os.environ on Windows is case-insensitive; its dict copy is not.
    e = {key.upper(): value for key, value in env.items()}
    roots = []
    if e.get('VCTOOLSREDISTDIR'):
        roots.append(Path(e['VCTOOLSREDISTDIR']))
    vc = []
    if e.get('VCINSTALLDIR'):
        vc.append(Path(e['VCINSTALLDIR']))
    if e.get('VSINSTALLDIR'):
        vc.append(Path(e['VSINSTALLDIR']) / 'VC')
    def version(path):
        return tuple(int(x) for x in path.name.split('.') if x.isdigit())
    for base in vc:
        roots.extend(sorted((base / 'Redist' / 'MSVC').glob('14.*'), key=version, reverse=True))
    for root in roots:
        for kit in sorted((root / 'x64').glob('Microsoft.VC*.CRT'), reverse=True):
            if all((kit / dll).is_file() for dll in ('vcruntime140.dll', 'msvcp140.dll')):
                return kit
    raise RuntimeError('No x64 VC release CRT in VS redist paths: ' + ', '.join(map(str, roots)))
def gather(src,b,install,stage,crt):
    out=stage/'bin'
    shutil.copytree(install/'bin',out)
    shutil.copytree(install/'share',stage/'share')
    for p in (install/'libexec').glob('*.exe'): shutil.copy2(p,out/p.name)
    dep=b/'vcpkg_installed'/'x64-windows'
    for dll in (dep/'bin').glob('*.dll'): shutil.copy2(dll,out/dll.name)
    # The build's own post-build deploy step resolves the Qt plugin set for this Qt version.
    for group in ['platforms','imageformats','styles','iconengines','tls','networkinformation','platforminputcontexts','generic']:
        candidates=[b/'bin'/group]+[p for p in dep.glob('**/'+group) if 'debug' not in [x.lower() for x in p.parts]]
        for base in candidates:
            if base.is_dir() and any(base.glob('*.dll')):
                shutil.copytree(base,out/group,dirs_exist_ok=True);break
    # App-local MS release runtime, never copy DLLs out of Windows/System32.
    for dll in crt.glob('*.dll'): shutil.copy2(dll,out/dll.name)
    for file in ['bin/ladybird.exe','bin/platforms/qwindows.dll','bin/ladybird-render.exe','bin/ladybird-net.exe','bin/vcruntime140.dll','share/Lagom/ladybird/ladybird.css']:
        if not (stage/file).is_file():raise RuntimeError('Missing from staging: '+file)
    shutil.copy2(src/'LICENSE',stage/'LICENSE-Ladybird.txt')
    notices=stage/'ThirdPartyNotices'; notices.mkdir()
    for p in (dep/'share').glob('*/copyright'):
        shutil.copy2(p,notices/(p.parent.name+'.txt'))
    (stage/'使用说明.txt').write_text('非官方原生 Windows x64 试验版。完整解压后双击 bin\\ladybird.exe。把整个目录放在普通用户可写的本地磁盘。浏览器菜单中的 Open portable data folder 打开配置目录。请先用公开网页测试。\nUpstream: https://github.com/LadybirdBrowser/ladybird @ '+PIN,encoding='utf-8-sig')
def build(src,out):
    if sys.platform!='win32':raise RuntimeError('Requires native Windows x64, VS x64 Developer Shell and clang-cl.')
    for t in ['clang-cl','cl','ninja','cmake','git','rustup']:
        if not shutil.which(t):raise RuntimeError('Missing build tool: '+t)
    env=os.environ.copy()
    crt=find_crt(env)
    print('Using x64 release CRT:', crt, flush=True)
    prepare(src)
    env.update(LADYBIRD_SOURCE_DIR=str(src),LADYBIRD_MAIN_SOURCE_DIR=str(src),VCPKG_ROOT=str(src/'Build'/'vcpkg-release'),RUSTFLAGS='-C target-cpu=x86-64-v2')
    cmd('rustup','show','active-toolchain',cwd=src,env=env)
    cmd(sys.executable,'Meta/ladybird.py','vcpkg','--preset','Release',cwd=src,env=env)
    b=src/'Build'/'portable-native'
    cmd('cmake','--preset','Release','-B',b,'-DLADYBIRD_BASELINE_CPU_TARGET=ON','-DENABLE_LAGOM_TESTS=OFF','-DBUILD_TESTING=OFF','-DLADYBIRD_BUILD_QT=ON','-DLADYBIRD_ENABLE_UPDATE_CHECK=OFF',cwd=src,env=env)
    cmd('cmake','--build',b,'--parallel',os.getenv('LB_JOBS','4'),cwd=src,env=env)
    out.parent.mkdir(parents=True,exist_ok=True)
    # Stage/trial must live under a SHORT path: the portable runtime dir goes
    # inside the trial copy and its IPC socket path must fit sockaddr_un
    # (108 chars). Under the CI workspace path (kit/dist/lbpk-...) the runtime
    # dir alone was 112 chars, so ladybird.exe only showed "could not
    # initialize / runtime directory path is too long" and the GUI smoke
    # timed out. src sits at a short root in CI (the workflow moves it to
    # <drive>:\lb) and next to the kit locally, so use src.parent. src and
    # out are on the same drive in both layouts, so os.replace still works.
    with tempfile.TemporaryDirectory(prefix='lbpk-',dir=src.parent) as work:
        work=Path(work);install=work/'install';stage=work/'Portable';stage.mkdir()
        cmd('cmake','--install',b,'--config','RelWithDebInfo','--prefix',install,cwd=src,env=env)
        gather(src,b,install,stage,crt)
        # Test a COPY. Never ship the build user's profile, history, or smoke-test cache.
        trial=work/'Moved Test';shutil.copytree(stage,trial);check_gui(trial)
        with zipfile.ZipFile(work/'validated.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(stage.rglob('*')):
                if p.is_file():z.write(p,p.relative_to(stage).as_posix())
        os.replace(work/'validated.zip',out)
    print('GUI + engine smoke passed:',out,hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('--out',type=Path,default=HERE/'dist'/'Ladybird-Portable-x64.zip');a=ap.parse_args();build(a.source.resolve(),a.out.resolve())
