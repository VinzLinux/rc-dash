import os, sys, pefile
os.chdir(sys.argv[1])
dlls = {f.lower(): f for f in os.listdir(".") if f.lower().endswith(".dll")}
def imports(f):
    pe = pefile.PE(f, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"], pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
    noms = [e.dll.decode().lower() for e in getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])]
    noms += [e.dll.decode().lower() for e in getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", [])]
    return noms
besoin, a_voir = set(), ["tesseract.exe"]
while a_voir:
    for d in imports(a_voir.pop()):
        if d in dlls and d not in besoin:
            besoin.add(d); a_voir.append(dlls[d])
print(len(besoin), "DLL nécessaires sur", len(dlls))
for d in dlls:
    if d not in besoin:
        os.remove(dlls[d])
