package ly.pharmacyhub.app;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.widget.Toast;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class MainActivity extends Activity {
    private WebView view;
    private UpdateManager updates;
    private ValueCallback<Uri[]> chooser;
    private String pendingContent;
    private static final int PICK=701, SAVE=702, SCAN=703;
    private int scanToken;
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        updates=new UpdateManager(this);
        getWindow().setStatusBarColor(0xff102e42);
        getWindow().setNavigationBarColor(0xff102e42);
        view = new WebView(this); setContentView(view);
        WebSettings s=view.getSettings();
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false); s.setAllowContentAccess(true);
        s.setBlockNetworkLoads(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        view.addJavascriptInterface(new Bridge(),"AndroidHub");
        view.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r){return true;}
        });
        view.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onConsoleMessage(ConsoleMessage message){
                if(message.message().startsWith("HUB_") || message.messageLevel()==ConsoleMessage.MessageLevel.ERROR) android.util.Log.i("PharmacyHub",message.message());
                return true;
            }
            @Override public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams p){
                if(chooser!=null)chooser.onReceiveValue(null);chooser=cb;
                try{startActivityForResult(p.createIntent(),PICK);}catch(Exception e){chooser.onReceiveValue(null);chooser=null;}
                return true;
            }
        });
        try (java.io.InputStream input = getAssets().open("index.html");
             java.io.ByteArrayOutputStream buffer = new java.io.ByteArrayOutputStream()) {
            byte[] bytes = new byte[8192]; int count;
            while ((count=input.read(bytes))!=-1) buffer.write(bytes,0,count);
            view.loadDataWithBaseURL("https://hub.local/index.html",buffer.toString("UTF-8"),"text/html","UTF-8",null);
            view.postDelayed(new Runnable(){public void run(){updates.check(false);}},1500);
        } catch (Exception e) {
            android.util.Log.e("PharmacyHub","Unable to load bundled application",e);
            android.widget.TextView error = new android.widget.TextView(this);
            error.setText("Unable to load Pharmacy Hub: "+e.getMessage());setContentView(error);
        }
    }
    private void finishScan(String code) {
        int token=scanToken;
        scanToken=0;
        if(token==0 || isFinishing() || isDestroyed())return;
        String value=code==null?"null":org.json.JSONObject.quote(code);
        view.evaluateJavascript("window.packScanned && window.packScanned("+token+","+value+")",null);
    }
    final class Bridge {
        @JavascriptInterface public void scanPack(int token,boolean arabic){
            runOnUiThread(()->{
                if(scanToken!=0||token<=0||isFinishing()||isDestroyed())return;
                scanToken=token;
                try{
                    startActivityForResult(new Intent(MainActivity.this,ScannerActivity.class)
                        .putExtra("ar",arabic),SCAN);
                }catch(RuntimeException ex){
                    finishScan("");
                }
            });
        }
        @JavascriptInterface public void checkForUpdates(){runOnUiThread(new Runnable(){public void run(){updates.check(true);}});}
        @JavascriptInterface public void saveFile(String name,String content,String mime) {
            if(content==null||content.length()>85_000_000)return;
            runOnUiThread(new Runnable(){ @Override public void run(){
                if(pendingContent!=null){Toast.makeText(MainActivity.this,"An export is already open",Toast.LENGTH_SHORT).show();return;}
                pendingContent=content;
                Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType(mime);i.putExtra(Intent.EXTRA_TITLE,name);
                try{startActivityForResult(i,SAVE);}catch(Exception e){pendingContent=null;Toast.makeText(MainActivity.this,"Cannot open file picker",Toast.LENGTH_LONG).show();}
            }});
        }
    }
    @Override protected void onActivityResult(int req,int result,Intent data){
        super.onActivityResult(req,result,data);
        if(req==SCAN){
            finishScan(result==RESULT_OK&&data!=null?data.getStringExtra("code"):null);
            return;
        }
        if(req==UpdateManager.INSTALL_PERMISSION){updates.permissionResult();return;}
        if(req==PICK&&chooser!=null){chooser.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result,data));chooser=null;}
        if(req==SAVE){String content=pendingContent;pendingContent=null;if(result==RESULT_OK&&data!=null&&data.getData()!=null&&content!=null){try(OutputStream o=getContentResolver().openOutputStream(data.getData(),"wt")){if(o==null)throw new Exception("Cannot open destination");o.write(content.getBytes(StandardCharsets.UTF_8));Toast.makeText(this,"Export saved",Toast.LENGTH_SHORT).show();}catch(Exception e){Toast.makeText(this,"Export failed: "+e.getMessage(),Toast.LENGTH_LONG).show();}}}
    }
    @Override public void onBackPressed(){view.evaluateJavascript("document.getElementById('modal').open ? (closeModal(), true) : false",new ValueCallback<String>() { @Override public void onReceiveValue(String x) { if(!"true".equals(x))finish(); }});}
}
