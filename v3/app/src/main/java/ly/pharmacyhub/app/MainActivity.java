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
    private ValueCallback<Uri[]> chooser;
    private String pendingContent;
    private static final int PICK=701, SAVE=702;
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().setStatusBarColor(0xff00695e);
        getWindow().setNavigationBarColor(0xff00695e);
        view = new WebView(this); setContentView(view);
        WebSettings s=view.getSettings();
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false); s.setAllowContentAccess(true);
        s.setBlockNetworkLoads(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        view.addJavascriptInterface(new Bridge(),"AndroidHub");
        view.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r){return true;}
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r){
                Uri u=r.getUrl();
                if ("https".equals(u.getScheme()) && "hub.local".equals(u.getHost()) && "/index.html".equals(u.getPath())) {
                    try {return new WebResourceResponse("text/html","UTF-8",getAssets().open("index.html"));}catch(Exception ignored){}
                }
                return null;
            }
        });
        view.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams p){
                if(chooser!=null)chooser.onReceiveValue(null);chooser=cb;
                try{startActivityForResult(p.createIntent(),PICK);}catch(Exception e){chooser.onReceiveValue(null);chooser=null;}
                return true;
            }
        });
        view.loadUrl("https://hub.local/index.html");
    }
    final class Bridge {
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
        if(req==PICK&&chooser!=null){chooser.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result,data));chooser=null;}
        if(req==SAVE){String content=pendingContent;pendingContent=null;if(result==RESULT_OK&&data!=null&&data.getData()!=null&&content!=null){try(OutputStream o=getContentResolver().openOutputStream(data.getData(),"wt")){if(o==null)throw new Exception("Cannot open destination");o.write(content.getBytes(StandardCharsets.UTF_8));Toast.makeText(this,"Export saved",Toast.LENGTH_SHORT).show();}catch(Exception e){Toast.makeText(this,"Export failed: "+e.getMessage(),Toast.LENGTH_LONG).show();}}}
    }
    @Override public void onBackPressed(){view.evaluateJavascript("document.getElementById('modal').open ? (closeModal(), true) : false",new ValueCallback<String>() { @Override public void onReceiveValue(String x) { if(!"true".equals(x))finish(); }});}
}
