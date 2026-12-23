"""Standard per-user Windows Installer. Install program files only; never add the data tree."""
from pathlib import Path
import msilib as m
from msilib import schema, sequence
import uuid

PRODUCT = "{6F008BBF-9B0E-49AB-AF99-A691058E49EA}"
FAMILY = "{6E3B85CD-E564-4F45-B138-085769AD3BC9}"


def make_msi(tree, dest):
    if dest.exists() or not m.AMD64:
        raise ValueError("new x64 installer path required")
    db=m.init_database(str(dest),schema,"IL LABS RuleLens",PRODUCT,"1.0.0","IL LABS")
    summary=db.GetSummaryInformation(2)
    summary.SetProperty(m.PID_WORDCOUNT,10)  # long names, compressed, standard user
    summary.SetProperty(m.PID_PAGECOUNT,500)
    summary.Persist()
    del summary
    allowed={"InstallInitialize","InstallFinalize","InstallFiles","FileCost","CostInitialize",
        "CostFinalize","InstallValidate","ExecuteAction","CreateShortcuts","PublishComponents",
        "PublishFeatures","PublishProduct","ProcessComponents","RegisterProduct","RemoveFiles",
        "RemoveShortcuts","UnpublishComponents","UnpublishFeatures","InstallAdminPackage",
        "RegisterUser","LaunchConditions","RemoveFolders","CreateFolders","WriteRegistryValues","RemoveRegistryValues"}
    for name in sequence.tables:
        rows=[row for row in getattr(sequence,name) if row[0] in allowed]
        if rows:
            m.add_data(db,name,rows)
    m.add_data(db,"Property",[("UpgradeCode",FAMILY),("ARPNOMODIFY","1"),
        ("ARPCOMMENTS","Local policy review. User data is retained when removed."),
        ("INSTALLLEVEL","1"),("LIMITUI","1")])
    m.add_data(db,"LaunchCondition",[("VersionNT64 OR Installed","Requires Windows x64.")])
    cab=m.CAB("RuleLens.cab")
    feature=m.Feature(db,"RuleLens","RuleLens","IL LABS",1)
    m.add_data(db,"Directory",[
        ("TARGETDIR",None,"SourceDir"),("LocalAppDataFolder","TARGETDIR","."),
        ("ProgramMenuFolder","TARGETDIR","."),("UsrPrograms","LocalAppDataFolder","Programs"),
        ("Studio","UsrPrograms","IL-LABS"),("INSTALLDIR","Studio","RuleLens")])
    dirs={tree:"INSTALLDIR"}
    main_component=None
    owners={}
    # Unique IDs and short names avoid collisions among Tcl, locales and bundled licences.
    for n,file in enumerate(sorted(tree.rglob("*")),1):
        parent=dirs[file.parent]
        file.name.encode("ascii")
        if file.is_dir():
            newdir="D%06d"%n
            m.add_data(db,"Directory",[(newdir,parent,"D%06d|%s"%(n,file.name))])
            dirs[file]=newdir
            continue
        ident="F%06d"%n
        path=file.relative_to(tree).as_posix()
        # Keep each directory together. Store only the component marker in HKCU.
        if parent not in owners:
            comp="C%06d"%n
            owners[parent]=comp
            key="K%06d"%n
            guid="{"+str(uuid.uuid5(uuid.UUID(PRODUCT),str(file.parent.relative_to(tree)))).upper()+"}"
            m.add_data(db,"Component",[(comp,guid,parent,260,None,key)])
            m.add_data(db,"Registry",[(key,1,r"Software\IL-LABS\RuleLens\Components",comp,"#1",comp)])
            m.add_data(db,"FeatureComponents",[(feature.id,comp)])
        comp=owners[parent]
        seq,logical=cab.append(str(file),file.name,ident)
        m.add_data(db,"File",[(ident,comp,ident+"|"+file.name,file.stat().st_size,None,None,512,seq)])
        if path=="RuleLens.exe":
            main_component=comp
            m.add_data(db,"Shortcut",[("RuleLens","ProgramMenuFolder","RULENS|IL LABS RuleLens",
                comp,"[#"+ident+"]",None,"IL LABS RuleLens",None,None,None,1,"INSTALLDIR")])
    if not main_component:
        raise RuntimeError("missing desktop executable")
    for n,folder in enumerate([*dirs.values(),"Studio"]):
        m.add_data(db,"RemoveFile",[("Folder%06d"%n,main_component,None,folder,2)])
    cab.commit(db)
    db.Commit()
