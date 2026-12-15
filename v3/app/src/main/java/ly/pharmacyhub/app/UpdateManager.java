package ly.pharmacyhub.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.widget.Toast;
import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HashSet;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;

final class UpdateManager {
    static final int INSTALL_PERMISSION=703;
    static final String APK_NAME="PharmacyPriceHub.apk";
    static final String CACHE_NAME="verified-update.apk";
    private static final String OWNER_REPO="resan993-coder/resan993-coder.github.io-";
    private static final String MANIFEST="https://raw.githubusercontent.com/"+OWNER_REPO+"/pharmacy-hub-update-channel/update.json";
    private static final long MAX_APK=50L*1024*1024;
    private final Activity activity;
    private final AtomicBoolean busy=new AtomicBoolean(false);
    private Release pending;
    UpdateManager(Activity activity){this.activity=activity;}

    private static final class Release {
        final long code,size;
        final String version,tag,sha,notes;
        Release(JSONObject j)throws Exception {
            code=j.getLong("versionCode");
            version=j.getString("versionName");
            tag=j.getString("tag");
            sha=j.getString("sha256").toLowerCase(java.util.Locale.ROOT);
            size=j.getLong("size");
            notes=j.optString("notes","");
            if(code<=0||code>2100000000L||!version.matches("[0-9]+\\.[0-9]+(\\.[0-9]+)?")||!tag.equals("phub-v"+version)||!sha.matches("[0-9a-f]{64}")||size<=0||size>MAX_APK||notes.length()>4000)throw new IOException("Invalid update manifest");
        }
        String url(){return "https://github.com/"+OWNER_REPO+"/releases/download/"+tag+"/"+APK_NAME;}
    }
    private static boolean allowed(URL url) {
        String h=url.getHost().toLowerCase(java.util.Locale.ROOT);
        return "https".equals(url.getProtocol())&&url.getUserInfo()==null&&(url.getPort()==-1||url.getPort()==443)
            &&(h.equals("github.com")||h.equals("raw.githubusercontent.com")||h.equals("release-assets.githubusercontent.com")||h.equals("objects.githubusercontent.com")||h.equals("github-releases.githubusercontent.com"));
    }
    private HttpsURLConnection connect(String address)throws Exception{
        URL url=new URL(address);
        for(int i=0;i<6;i++){
            if(!allowed(url))throw new IOException("Untrusted download address");
            HttpsURLConnection c=(HttpsURLConnection)url.openConnection();
            c.setInstanceFollowRedirects(false);c.setConnectTimeout(8000);c.setReadTimeout(20000);
            c.setRequestProperty("User-Agent","PharmacyHub-Android-Updater/1");c.setRequestProperty("Cache-Control","no-cache");
            int status=c.getResponseCode();
            if(status>=300&&status<400){
                String next=c.getHeaderField("Location");c.disconnect();
                if(next==null)throw new IOException("Missing redirect");url=new URL(url,next);continue;
            }
            if(status!=200){c.disconnect();throw new IOException("Update server HTTP "+status);}
            return c;
        }
        throw new IOException("Too many redirects");
    }
    private byte[] getManifest()throws Exception{
        HttpsURLConnection c=connect(MANIFEST);
        try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] buf=new byte[4096];int n;while((n=in.read(buf))!=-1){if(out.size()+n>32768)throw new IOException("Update manifest too large");out.write(buf,0,n);}
            return out.toByteArray();
        }finally{c.disconnect();}
    }
    private long installedCode()throws Exception{
        PackageInfo p=activity.getPackageManager().getPackageInfo(activity.getPackageName(),0);
        return Build.VERSION.SDK_INT>=28?p.getLongVersionCode():p.versionCode;
    }
    private String installedName(){
        try{return activity.getPackageManager().getPackageInfo(activity.getPackageName(),0).versionName;}
        catch(Exception e){return "unknown";}
    }
    private void ui(final Runnable r){activity.runOnUiThread(new Runnable(){public void run(){if(!activity.isFinishing()&&!activity.isDestroyed())r.run();}});}
    private void toast(final String s){ui(new Runnable(){public void run(){Toast.makeText(activity,s,Toast.LENGTH_LONG).show();}});}
    void check(final boolean manual){
        if(!manual){
            long last=activity.getPreferences(0).getLong("last_update_check",0L);
            if(System.currentTimeMillis()-last<6L*60*60*1000)return;
        }
        if(!busy.compareAndSet(false,true)){if(manual)toast("An update check is already running.");return;}
        if(manual)toast("Checking for updates...");
        new Thread(new Runnable(){public void run(){
            try{
                JSONObject json=new JSONObject(new String(getManifest(),StandardCharsets.UTF_8));
                long version=json.getLong("versionCode");
                long current=installedCode();
                activity.getPreferences(0).edit().putLong("last_update_check",System.currentTimeMillis()).apply();
                if(version<=current){
                    android.util.Log.i("PharmacyHub","HUB_UPDATE_CURRENT installed="+current+" channel="+version);
                    if(manual)toast("Version "+installedName()+" is up to date.");
                    return;
                }
                final Release release=new Release(json);
                android.util.Log.i("PharmacyHub","HUB_UPDATE_AVAILABLE version="+release.version);
                ui(new Runnable(){public void run(){
                    new AlertDialog.Builder(activity).setTitle("Update "+release.version+" available")
                    .setMessage((release.notes.isEmpty()?"A new tested version is available.":release.notes)+"\n\nDownload size: "+Math.max(1,(release.size+1023)/1024)+" KB. Your local data stays in the app.")
                    .setNegativeButton("Later",null).setPositiveButton("Download",new android.content.DialogInterface.OnClickListener(){public void onClick(android.content.DialogInterface d,int w){download(release);}}).show();
                }});
            }catch(Exception e){android.util.Log.w("PharmacyHub","HUB_UPDATE_CHECK_FAILED "+e.getMessage());if(manual)toast("Unable to check for updates. Try again when connected.");}
            finally{busy.set(false);}
        }},"phub-check").start();
    }
    private static String hex(byte[] bytes){
        StringBuilder b=new StringBuilder(bytes.length*2);
        for(byte x:bytes)b.append(String.format(java.util.Locale.ROOT,"%02x",x&255));
        return b.toString();
    }
    private File target(){return new File(activity.getCacheDir(),CACHE_NAME);}
    private void download(final Release r){
        if(!busy.compareAndSet(false,true))return;
        toast("Downloading verified update...");
        new Thread(new Runnable(){public void run(){
            File tmp=new File(activity.getCacheDir(),"update.part.apk");tmp.delete();
            try{
                MessageDigest digest=MessageDigest.getInstance("SHA-256");
                HttpsURLConnection c=connect(r.url());long total=0;
                try(InputStream in=c.getInputStream();FileOutputStream out=new FileOutputStream(tmp)){
                    byte[] buf=new byte[32768];int n;while((n=in.read(buf))!=-1){total+=n;if(total>r.size||total>MAX_APK)throw new IOException("Update exceeds declared size");out.write(buf,0,n);digest.update(buf,0,n);}out.getFD().sync();
                }finally{c.disconnect();}
                if(total!=r.size||!hex(digest.digest()).equals(r.sha))throw new IOException("Update integrity check failed");
                verifyPackage(tmp,r);
                File dest=target();if(dest.exists()&&!dest.delete())throw new IOException("Cannot replace previous download");
                if(!tmp.renameTo(dest))throw new IOException("Cannot save update");
                pending=r;
                android.util.Log.i("PharmacyHub","HUB_UPDATE_VERIFIED version="+r.version);
                ui(new Runnable(){public void run(){new AlertDialog.Builder(activity).setTitle("Update ready").setMessage("Version "+r.version+" is verified. Finish any unfinished edits first. Android will ask you to confirm installation.").setNegativeButton("Later",null).setPositiveButton("Install now",new android.content.DialogInterface.OnClickListener(){public void onClick(android.content.DialogInterface d,int w){install();}}).show();}});
            }catch(Exception e){tmp.delete();android.util.Log.w("PharmacyHub","HUB_UPDATE_DOWNLOAD_FAILED "+e.getMessage());toast("Update rejected or download failed. Your current app is unchanged.");}
            finally{busy.set(false);}
        }},"phub-download").start();
    }
    private Signature[] signatures(PackageInfo p){
        return Build.VERSION.SDK_INT>=28&&p.signingInfo!=null?p.signingInfo.getApkContentsSigners():p.signatures;
    }
    private void verifyPackage(File file,Release r)throws Exception{
        PackageManager pm=activity.getPackageManager();
        int flags=Build.VERSION.SDK_INT>=28?PackageManager.GET_SIGNING_CERTIFICATES:PackageManager.GET_SIGNATURES;
        PackageInfo current=pm.getPackageInfo(activity.getPackageName(),flags);
        PackageInfo next=pm.getPackageArchiveInfo(file.getAbsolutePath(),flags);
        if(next==null||!activity.getPackageName().equals(next.packageName))throw new IOException("Update package mismatch");
        long v=Build.VERSION.SDK_INT>=28?next.getLongVersionCode():next.versionCode;
        if(v!=r.code||v<=installedCode()||!r.version.equals(next.versionName))throw new IOException("Update version mismatch");
        Signature[] a=signatures(current),b=signatures(next);
        if(a==null||b==null||a.length==0||!new HashSet<Signature>(Arrays.asList(a)).equals(new HashSet<Signature>(Arrays.asList(b))))throw new IOException("Update signing certificate mismatch");
    }
    private void install(){
        if(pending==null||!target().isFile()){toast("Download the update again.");return;}
        if(!activity.getPackageManager().canRequestPackageInstalls()){
            new AlertDialog.Builder(activity).setTitle("Allow installation from Pharmacy Hub")
            .setMessage("Android requires permission for this app to install its own verified updates. Only enable this app's installation permission. You can turn it off afterward.")
            .setNegativeButton("Cancel",null).setPositiveButton("Open settings",new android.content.DialogInterface.OnClickListener(){public void onClick(android.content.DialogInterface d,int w){
                try{activity.startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+activity.getPackageName())),INSTALL_PERMISSION);}
                catch(Exception e){toast("Installation permission settings unavailable.");}
            }}).show();return;
        }
        try{
            verifyPackage(target(),pending);
            Uri uri=Uri.parse("content://"+activity.getPackageName()+".updates/"+APK_NAME);
            Intent intent=new Intent(Intent.ACTION_VIEW);intent.setDataAndType(uri,"application/vnd.android.package-archive");intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            intent.setClipData(android.content.ClipData.newRawUri("Pharmacy Hub update",uri));
            activity.startActivity(intent);
        }catch(Exception e){toast("Unable to install verified update: "+e.getMessage());}
    }
    void permissionResult(){if(activity.getPackageManager().canRequestPackageInstalls())install();else toast("Installation not authorized. Current app retained.");}
}
