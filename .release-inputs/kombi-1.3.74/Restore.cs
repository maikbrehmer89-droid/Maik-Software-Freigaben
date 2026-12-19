using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Windows.Forms;
using System.Text.RegularExpressions;
class Restore174 {
    const string NameOld="b88abe7a76d4baffb489b4416f659f34d27702b8a50238a62b67084803454f67";
    const string NameNew="8a74be781d9f5dfaa1ae9637ef14080bc3e49cb94c8d1494621628b90045ba7d";
    static string Hash(string p) {
        using (var file=File.OpenRead(p))
        using (var sha=SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(file)).Replace("-","").ToLowerInvariant();
    }
    static bool Ordinary(string p) {
        return (File.GetAttributes(p)&FileAttributes.ReparsePoint)==0;
    }
    static void Restore(string p) {
        p=Path.GetFullPath(p);
        if (!String.Equals(Path.GetFileName(p),"CADDesigner2D.exe",StringComparison.OrdinalIgnoreCase) || !Ordinary(p) || Hash(p)!=NameNew)
            throw new InvalidOperationException("Bitte die installierte CADDesigner2D.exe von Kombi 1.3.74 auswählen.");
        var root=Path.GetDirectoryName(p);
        var dir=Path.Combine(root,"CAD-Update-Backups");
        if (!Directory.Exists(dir) || !Ordinary(root) || !Ordinary(dir))
            throw new InvalidOperationException("Der Ordner CAD-Update-Backups wurde nicht gefunden.");
        var matches=Directory.EnumerateFiles(dir,"*.exe").Where(f=>Regex.IsMatch(Path.GetFileName(f),@"^CutDesigner-1[.]3[.]73-[a-fA-F0-9]{32}[.]exe$")&&Ordinary(f)&&Hash(f)==NameOld);
        string src=matches.FirstOrDefault();
        if (src==null) throw new InvalidOperationException("Keine passende Sicherung von Kombi 1.3.73 gefunden.");
        string nonce=Guid.NewGuid().ToString("N");
        string temp=Path.Combine(root,".Kombi-restore-"+nonce+".tmp");
        string backup=Path.Combine(dir,"Kombi-1.3.74-vor-Rueckkehr-"+nonce+".exe");
        try {
            File.Copy(src,temp,false);
            if(Hash(temp)!=NameOld||Hash(p)!=NameNew) throw new InvalidOperationException("Die Programmdateien haben sich verändert.");
            File.Replace(temp,p,backup);
            if(Hash(p)!=NameOld||Hash(backup)!=NameNew) throw new InvalidOperationException("Wiederherstellung nicht bestätigt.");
        } finally { if(File.Exists(temp))File.Delete(temp); }
    }
    [STAThread] static int Main(string[] args) {
        bool test=args.Length==2&&args[0]=="--test-restore";
        try {
            if(test){Restore(args[1]);return 0;}
            using(var open=new OpenFileDialog()) {
                open.Title="Installierte CADDesigner2D.exe auswählen";
                open.Filter="CADDesigner2D.exe|CADDesigner2D.exe";
                if(open.ShowDialog()!=DialogResult.OK)return 0;
                if(MessageBox.Show("Kombi 1.3.74 aus der Sicherung durch 1.3.73 ersetzen? Zeichnungen und Aufträge bleiben unverändert.","Kombi – Rückkehr zu 1.3.73",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return 0;
                Restore(open.FileName);
            }
            MessageBox.Show("Kombi 1.3.73 ist wiederhergestellt.","Kombi – Rückkehr zu 1.3.73");
            return 0;
        } catch(Exception e) {
            if(!test)MessageBox.Show(e.Message+"\nSchließe den CAD Designer vor der Rückkehr.","Rückkehr nicht bestätigt",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
    }
}
