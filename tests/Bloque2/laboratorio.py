"""Laboratorio B2 local. Solo opera sobre proyectos nuevos con marca privada."""
import os, sys, subprocess, tempfile, socket, json, uuid, re, shutil, importlib.util
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'performance'), str(ROOT/'docker')]
from lab import command, copy_sources, instrument, free_subnet, inject, K6, samples
spec = importlib.util.spec_from_file_location("capture", ROOT/'docker/capture-test.py')
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)
d = capture.demo
OUT = ROOT/'docs/bloque-2/evidencia'
LOCAL = ROOT/'artifacts/b2-local'
STAGES = ('antes', 'despues', 'transporte', 'regresiones')
if not __debug__:
    raise RuntimeError('Las comprobaciones de aislamiento requieren Python sin -O.')
# Una repetición conserva las mediciones entregadas y los punteros a los clones anteriores.
if run_id := os.getenv('B2_RUN'):
    if not re.fullmatch('[a-f0-9]{12}', run_id):
        raise ValueError('B2_RUN debe contener doce dígitos hexadecimales.')
    LOCAL = LOCAL/run_id
    OUT = LOCAL/'evidencia'
TOKEN = '__RequestVerificationToken'

def write(name, data):
    (OUT/(name+'.json')).write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf8')

def reference(root):
    # Exclusivamente en el directorio recién creado. Se conserva la copia local.
    revision = "fb7c9fdaf6978809b5b3308c20571ef0e37735ab"
    import zipfile
    archive=root/'base.zip'
    command('git','archive','-o',str(archive),revision,'src','compose.yaml','.dockerignore','docker/*.sh','docker/mssql.conf')
    with zipfile.ZipFile(archive) as files:
        files.extractall(root)
    for project in ['ErpSimulator.Api','Portal.Web','Portal.Infrastructure']:
        path=Path('src')/project/(project+'.csproj')
        shutil.copyfile(ROOT/path,root/path)
    infra=root/'src/Portal.Infrastructure'
    validator=infra/'Synchronization/ErpCatalogValidator.cs'
    inject(validator,'using System.Collections.Generic;', 'using System.Collections.Generic;\nusing System.Diagnostics.CodeAnalysis;')
    inject(validator,'    private static void Fail(', '    [DoesNotReturn]\n    private static void Fail(')
    validator.write_text(validator.read_text(encoding='utf8').replace('!.','.'), encoding='utf-8-sig')
    # Reutilizar exactamente los mismos contadores que en el candidato.
    instrument(root)
    inject(infra/'Integrations/Erp/ErpSimulatorClient.cs','var snapshot = await',
           'Console.WriteLine("PP_PERF " + JsonSerializer.Serialize(new { op = "catalog", '
           'bytes = response.Content.Headers.ContentLength }));\n            var snapshot = await')

def init(stage):
    assert stage in STAGES
    assert not (LOCAL/stage).exists(), 'Se conserva el laboratorio existente'
    assert command('docker','context','inspect','--format','{{.Endpoints.docker.Host}}').startswith('npipe://')
    name = 'portalpedidos-capture-'+uuid.uuid4().hex[:12]
    root = Path(tempfile.gettempdir())/name
    root.mkdir()
    LOCAL.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True)
    (LOCAL/stage).write_text(name)
    (root/'b2-lab').write_text(stage)
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port = s.getsockname()[1]
    (root/'.env').write_text(f'COMPOSE_PROJECT_NAME={name}\nPORTAL_HTTPS_PORT={port}\n')
    assert json.loads(command('docker','compose','--env-file',str(root/'.env'),'-f',str(ROOT/'compose.yaml'),'config','--format','json'))['name']==name
    print(name,port,flush=True)
    command('docker','network','create','--subnet',free_subnet(),'--label','com.docker.compose.project='+name,
            '--label','com.docker.compose.network=default',name+'_default')
    if stage=="antes": reference(root)
    else: copy_sources(root)
    for file in ['Initialize-Demo.ps1','capture-fixture.sql']:
        shutil.copyfile(ROOT/'docker'/file,root/'docker'/file)
    # Rondas manuales para aislar la medición. El worker sigue habilitado en Test-Capture.
    inject(root/'docker/setup.sh','"CatalogSync": {"Enabled": true}', '"CatalogSync": {"Enabled": false}')
    if stage=='antes' and 'ResponseHeadersRead' not in (root/'src/Portal.Infrastructure/Integrations/Erp/ErpSimulatorClient.cs').read_text(encoding='utf8'):
        p=root/'src/Portal.Infrastructure/Integrations/Erp/ErpSimulatorClient.cs'
        body=p.read_text(encoding='utf8')
        body=body.replace('catch (HttpRequestException)\n        {','catch (HttpRequestException error)\n        {\n            Console.WriteLine("B2_EXCEPTION " + error.GetType().Name + " " + error.HttpRequestError);',1)
        p.write_text(body,encoding='utf8')
    command('powershell','-NoProfile','-ExecutionPolicy','Bypass','-File','docker/Initialize-Demo.ps1',cwd=root,timeout=600)
    connect(stage)
    d.execute_sql((ROOT/'docker/capture-fixture.sql').read_text(encoding='utf8'))
    capture.sync()
    print('Semilla preparada',flush=True)

def connect(stage):
    global root, name
    assert stage in STAGES
    name=(LOCAL/stage).read_text()
    assert re.fullmatch('portalpedidos-capture-[a-f0-9]{12}',name)
    root=Path(tempfile.gettempdir())/name
    assert (root/'b2-lab').read_text()==stage
    capture.connect(root)
    assert d.COMPOSE[-1]==name
    for service in ('portal','erp','sql'):
        cid=command(*d.COMPOSE,'ps','-q',service)
        assert command('docker','inspect','--format','{{index .Config.Labels "com.docker.compose.project"}}',cid)==name
    assert d.sql('SELECT DB_NAME() db')[0]['db']=='PortalPedidosDockerDemo'
    # Puerto publicado solo en IPv4. Conservar localhost para validar nombre y certificado.
    original=socket.getaddrinfo
    def ipv4(host,port,*args,**kwargs):
        return original('127.0.0.1' if host=='localhost' else host,port,*args,**kwargs)
    socket.getaddrinfo=ipv4

if __name__=='__main__':
    if sys.argv[2]=='crear':
        init(sys.argv[1])
    else:
        connect(sys.argv[1])
        assert sys.argv[2]=='detener'
        command(*d.COMPOSE,'stop','portal','erp','sql')
