package ly.pharmacyhub.app;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.hardware.camera2.*;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.media.Image;
import android.media.ImageReader;
import android.os.*;
import android.text.InputFilter;
import android.text.InputType;
import android.util.Size;
import android.view.*;
import android.widget.*;
import java.util.Arrays;
import java.util.List;

/** The only screen that opens the camera. No file storage or network operations. */
public final class ScannerActivity extends Activity {
    private static final int ACCESS=90, INK=0xff102e42, MINT=0xff93f0d1;
    private boolean arabic, resumed, requested, opening, submitting, manual, failed, sideways;
    private SurfaceView preview;
    private FrameLayout stage;
    private Guide guide;
    private TextView info;
    private Button light, zoom;
    private CameraManager manager;
    private CameraDevice camera;
    private CameraCaptureSession session;
    private CaptureRequest.Builder request;
    private ImageReader frames;
    private HandlerThread thread;
    private Handler decoder;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private String cameraId;
    private int generation;
    private boolean lit, magnified, autofocus, hasFlash;
    private Rect sensor;
    private float maximumZoom;
    private Size size;

    private String t(String en,String ar){ return arabic?ar:en; }
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private TextView label(String s,int sp,int color) {
        TextView text=new TextView(this);
        text.setText(s);text.setTextSize(sp);text.setGravity(Gravity.CENTER);text.setTextColor(color);
        text.setPadding(dp(8),dp(5),dp(8),dp(5));
        return text;
    }
    private Button action(String s,View.OnClickListener onClick) {
        Button b=new Button(this);
        b.setText(s);b.setAllCaps(false);b.setTextColor(Color.WHITE);b.setTextSize(15);
        b.setMinWidth(0);b.setMinimumWidth(0);b.setPadding(dp(4),0,dp(4),0);
        b.setOnClickListener(onClick);style(b,false);
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(50),1);
        lp.setMargins(dp(4),dp(4),dp(4),dp(4));b.setLayoutParams(lp);
        return b;
    }
    private void style(Button b,boolean active){
        GradientDrawable bg=new GradientDrawable();
        bg.setCornerRadius(dp(14));bg.setColor(active?MINT:0xff264a60);
        b.setTextColor(active?INK:Color.WHITE);b.setBackground(bg);b.setSelected(active);
    }
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        arabic=getIntent().getBooleanExtra("ar",false);
        getWindow().setStatusBarColor(INK);getWindow().setNavigationBarColor(INK);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout page=new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);page.setBackgroundColor(INK);
        page.setLayoutDirection(arabic?View.LAYOUT_DIRECTION_RTL:View.LAYOUT_DIRECTION_LTR);
        page.setPadding(0,dp(8),0,dp(10));
        TextView title=label(t("Scan barcode","مسح الباركود"),22,Color.WHITE);
        title.setTypeface(Typeface.DEFAULT_BOLD);page.addView(title);
        info=label(t("Starting camera…","جارٍ تشغيل الكاميرا…"),15,MINT);page.addView(info);
        stage=new FrameLayout(this);stage.setBackgroundColor(Color.BLACK);
        page.addView(stage,new LinearLayout.LayoutParams(-1,0,1));
        preview=new SurfaceView(this);guide=new Guide();
        stage.addView(preview,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        stage.addView(guide,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        preview.getHolder().addCallback(new SurfaceHolder.Callback(){
            public void surfaceCreated(SurfaceHolder h){startIfReady();}
            public void surfaceChanged(SurfaceHolder h,int f,int w,int height){startIfReady();}
            public void surfaceDestroyed(SurfaceHolder h){stopCamera();}
        });
        stage.addOnLayoutChangeListener((v,l,top,r,b,ol,ot,or,ob)->fit());
        stage.setOnClickListener(v->focus());
        LinearLayout controls=new LinearLayout(this);
        light=action(t("Light","ضوء"),v->{lit=!lit;apply();});
        zoom=action("2×",v->{magnified=!magnified;apply();});
        light.setVisibility(View.GONE);zoom.setVisibility(View.GONE);
        controls.addView(light);controls.addView(zoom);
        Button keyboard=action(t("Type code","إدخال يدوي"),v->typeCode());
        style(keyboard,true);controls.addView(keyboard);
        controls.addView(action(t("Cancel","إلغاء"),v->finish()));
        page.addView(label(t("On device · No photos saved","على الجهاز · لا تُحفظ أي صور"),13,0xffc3dce8));
        page.addView(controls);
        manager=getSystemService(CameraManager.class);
        thread=new HandlerThread("PackReader");thread.start();decoder=new Handler(thread.getLooper());
        setContentView(page);
    }
    private final class Guide extends View {
        private final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
        Guide(){super(ScannerActivity.this);}
        @Override protected void onDraw(Canvas c) {
            int w=getWidth(), h=getHeight();
            int left=(w-PackDecoder.guideWidth(w))/2,top=(h-PackDecoder.guideHeight(w,h))/2;
            pen.setStyle(Paint.Style.FILL);pen.setColor(0x82041421);
            c.drawRect(0,0,w,top,pen);c.drawRect(0,h-top,w,h,pen);
            c.drawRect(0,top,left,h-top,pen);c.drawRect(w-left,top,w,h-top,pen);
            pen.setStyle(Paint.Style.STROKE);pen.setStrokeWidth(dp(2));pen.setColor(MINT);
            c.drawRoundRect(left,top,w-left,h-top,dp(14),dp(14),pen);
        }
    }
    private void fit(){
        if(size==null||stage.getWidth()==0||stage.getHeight()==0)return;
        int w=sideways?size.getHeight():size.getWidth(), h=sideways?size.getWidth():size.getHeight();
        double k=Math.min(stage.getWidth()/(double)w,stage.getHeight()/(double)h);
        for(View v:new View[]{preview,guide}){
            int cw=(int)Math.round(k*w),ch=(int)Math.round(k*h);
            if(v.getLayoutParams().width!=cw||v.getLayoutParams().height!=ch)
                v.setLayoutParams(new FrameLayout.LayoutParams(cw,ch,Gravity.CENTER));
        }
    }
    @Override protected void onResume(){
        super.onResume();resumed=true;
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED){
            if(!requested){requested=true;requestPermissions(new String[]{Manifest.permission.CAMERA},ACCESS);}
            else info.setText(t("Allow camera in app settings or type the code.","اسمح بالكاميرا في الإعدادات أو أدخل الرمز يدوياً."));
        }else startIfReady();
    }
    @Override public void onRequestPermissionsResult(int id,String[] names,int[] result){
        super.onRequestPermissionsResult(id,names,result);
        if(id!=ACCESS)return;
        if(result.length>0&&result[0]==PackageManager.PERMISSION_GRANTED)startIfReady();
        else {
            info.setText(t("Camera off · You can type the code","الكاميرا مغلقة · يمكنك إدخال الرمز يدوياً"));
            if(!isFinishing())typeCode();
        }
    }
    private boolean chooseCamera() throws CameraAccessException {
        if(manager==null)return false;
        for(String id:manager.getCameraIdList()){
            CameraCharacteristics ch=manager.getCameraCharacteristics(id);
            if(!Integer.valueOf(CameraCharacteristics.LENS_FACING_BACK).equals(ch.get(CameraCharacteristics.LENS_FACING)))continue;
            StreamConfigurationMap map=ch.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
            if(map==null||map.getOutputSizes(SurfaceHolder.class)==null||map.getOutputSizes(ImageFormat.YUV_420_888)==null)continue;
            List<Size> outputs=Arrays.asList(map.getOutputSizes(SurfaceHolder.class));
            int best=Integer.MAX_VALUE;
            for(Size candidate:map.getOutputSizes(ImageFormat.YUV_420_888)){
                int w=candidate.getWidth(),h=candidate.getHeight();
                if(!outputs.contains(candidate)||w>1920||h>1080)continue;
                int score=Math.abs(w-1280)+Math.abs(h-720);
                if(score<best){best=score;size=candidate;}
            }
            if(size==null)continue;
            cameraId=id;
            Integer angle=ch.get(CameraCharacteristics.SENSOR_ORIENTATION);
            int rotation=getWindowManager().getDefaultDisplay().getRotation()*90;
            sideways=((angle==null?90:angle)+rotation)%180!=0;
            sensor=ch.get(CameraCharacteristics.SENSOR_INFO_ACTIVE_ARRAY_SIZE);
            Float max=ch.get(CameraCharacteristics.SCALER_AVAILABLE_MAX_DIGITAL_ZOOM);
            maximumZoom=max==null?1:max;
            hasFlash=Boolean.TRUE.equals(ch.get(CameraCharacteristics.FLASH_INFO_AVAILABLE));
            int[] modes=ch.get(CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES);
            if(modes!=null)for(int m:modes)if(m==CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE)autofocus=true;
            return true;
        }
        return false;
    }
    private void startIfReady(){
        if(!resumed||opening||submitting||manual||failed||camera!=null||
           checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED||
           !preview.getHolder().getSurface().isValid())return;
        opening=true;final int token=++generation;
        try{
            if(cameraId==null&&!chooseCamera()){fail(token);return;}
            fit();preview.getHolder().setFixedSize(size.getWidth(),size.getHeight());
            manager.openCamera(cameraId,new CameraDevice.StateCallback(){
                @Override public void onOpened(CameraDevice device){
                    if(token!=generation){device.close();return;}
                    camera=device;opening=false;configure(token);
                }
                @Override public void onDisconnected(CameraDevice d){d.close();fail(token);}
                @Override public void onError(CameraDevice d,int e){d.close();fail(token);}
            },ui);
        }catch(CameraAccessException|RuntimeException ex){fail(token);}
    }
    private void configure(final int token){
        try{
            frames=ImageReader.newInstance(size.getWidth(),size.getHeight(),ImageFormat.YUV_420_888,3);
            frames.setOnImageAvailableListener(new Listener(token,sideways),decoder);
            Surface view=preview.getHolder().getSurface(),reader=frames.getSurface();
            request=camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            request.addTarget(view);request.addTarget(reader);
            if(autofocus)request.set(CaptureRequest.CONTROL_AF_MODE,CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            camera.createCaptureSession(Arrays.asList(view,reader),new CameraCaptureSession.StateCallback(){
                @Override public void onConfigured(CameraCaptureSession s){
                    if(token!=generation){s.close();return;}
                    session=s;
                    info.setText(t("Center one code inside the frame","ضع رمزاً واحداً في وسط الإطار"));
                    light.setVisibility(hasFlash?View.VISIBLE:View.GONE);
                    zoom.setVisibility(sensor!=null&&maximumZoom>=2?View.VISIBLE:View.GONE);
                    apply();
                }
                @Override public void onConfigureFailed(CameraCaptureSession s){s.close();fail(token);}
            },ui);
        }catch(CameraAccessException|RuntimeException ex){fail(token);}
    }
    private void apply(){
        if(session==null)return;
        try{
            if(hasFlash)request.set(CaptureRequest.FLASH_MODE,lit?CaptureRequest.FLASH_MODE_TORCH:CaptureRequest.FLASH_MODE_OFF);
            if(sensor!=null&&maximumZoom>=2){
                Rect crop=new Rect(sensor);
                if(magnified)crop.inset(sensor.width()/4,sensor.height()/4);
                request.set(CaptureRequest.SCALER_CROP_REGION,crop);
            }
            session.setRepeatingRequest(request.build(),null,ui);
            style(light,lit);style(zoom,magnified);
        }catch(CameraAccessException|RuntimeException ex){fail(generation);}
    }
    private void focus(){
        if(session==null||!autofocus)return;
        try{
            request.set(CaptureRequest.CONTROL_AF_TRIGGER,CaptureRequest.CONTROL_AF_TRIGGER_CANCEL);
            session.capture(request.build(),null,ui);
            request.set(CaptureRequest.CONTROL_AF_TRIGGER,CaptureRequest.CONTROL_AF_TRIGGER_IDLE);
        }catch(CameraAccessException|RuntimeException ignored){}
    }
    private final class Listener implements ImageReader.OnImageAvailableListener {
        private final PackDecoder pack=new PackDecoder();
        private final int token;
        private final boolean portrait;
        private long next,seen;
        private String last;
        private boolean reported,done;
        Listener(int token,boolean portrait){this.token=token;this.portrait=portrait;}
        public void onImageAvailable(ImageReader source){
            try(Image image=source.acquireLatestImage()){
                if(image==null||done)return;
                if(!reported){reported=true;android.util.Log.i("PharmacyHub","HUB_CAMERA_FRAME");}
                long now=SystemClock.elapsedRealtime();
                if(now<next)return;
                next=now+115;
                Image.Plane plane=image.getPlanes()[0];
                String code=pack.read(plane.getBuffer(),image.getWidth(),image.getHeight(),plane.getRowStride(),portrait);
                if(code==null)return;
                // Two agreeing frames prevent transient misreads and a single scan returns only once.
                if(code.equals(last)&&now-seen<1200){
                    done=true;
                    ui.post(()->{if(generation==token&&resumed&&!manual)deliver(code);});
                }
                last=code;seen=now;
            }catch(RuntimeException ignored){ /* A closed session can still have a queued image. */ }
        }
    }
    private void typeCode(){
        if(manual||submitting)return;
        manual=true;stopCamera();
        EditText field=new EditText(this);field.setSingleLine(true);field.setTextDirection(View.TEXT_DIRECTION_LTR);
        field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(80)});
        field.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        field.setHint(t("Barcode","الباركود"));
        FrameLayout box=new FrameLayout(this);
        box.setPadding(dp(22),dp(8),dp(22),0);
        box.addView(field);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle(t("Type barcode","إدخال الباركود"))
            .setView(box)
            .setPositiveButton(t("Use code","استخدام الرمز"),null)
            .setNegativeButton(t("Cancel","إلغاء"),null).create();
        dialog.setOnDismissListener(d->{manual=false;if(!submitting)startIfReady();});
        dialog.setOnShowListener(d->{
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
                String s=field.getText().toString().trim();
                if(s.isEmpty()){field.setError(t("Enter a barcode","أدخل الباركود"));return;}
                deliver(s);dialog.dismiss();
            });
            field.setOnEditorActionListener((v,a,e)->{dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();return true;});
            field.requestFocus();
        });
        dialog.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE);
        dialog.show();
    }
    private void deliver(String code){
        if(submitting||isFinishing())return;
        submitting=true;guide.performHapticFeedback(HapticFeedbackConstants.CONFIRM);
        setResult(RESULT_OK,new Intent().putExtra("code",code));finish();
    }
    private void fail(int token){
        if(token!=generation)return;
        failed=true;stopCamera();
        info.setText(t("Camera unavailable · Type the code instead","الكاميرا غير متاحة · أدخل الرمز يدوياً"));
        android.util.Log.w("PharmacyHub","HUB_CAMERA_UNAVAILABLE");
    }
    private void stopCamera(){
        generation++;opening=false;lit=false;magnified=false;
        light.setVisibility(View.GONE);zoom.setVisibility(View.GONE);
        if(session!=null){session.close();session=null;}
        if(camera!=null){camera.close();camera=null;}
        if(frames!=null){
            ImageReader old=frames;frames=null;
            old.setOnImageAvailableListener(null,null);decoder.post(old::close);
        }
        request=null;
    }
    @Override protected void onPause(){resumed=false;stopCamera();super.onPause();}
    @Override protected void onDestroy(){stopCamera();thread.quitSafely();super.onDestroy();}
}
