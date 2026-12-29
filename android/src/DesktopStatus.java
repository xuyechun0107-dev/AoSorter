package com.aosorter.home;

import android.content.*;
import android.graphics.*;
import android.net.*;
import android.os.*;
import android.telephony.*;
import android.text.format.DateFormat;
import android.view.*;
import java.util.*;

/** A window-local clock and live indicators. Does not draw over other apps or read notifications. */
final class DesktopStatus extends View {
    private final Home h;
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path bolt=new Path();
    private final RectF arc=new RectF();
    private final float density;
    private final ConnectivityManager networks;
    private ConnectivityManager.NetworkCallback callback;
    private boolean running,wifi,cellular,charging;
    private boolean pulling;
    private float startX,startY;
    private final int pullThreshold;
    private int battery=-1,signal=-1,leftEdge,rightEdge;
    private String time="";
    private final BroadcastReceiver changes=new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent event){
            if(Intent.ACTION_BATTERY_CHANGED.equals(event.getAction()))readBattery(event);
            update();
        }
    };
    DesktopStatus(Home host){
        super(host);h=host;density=getResources().getDisplayMetrics().density;
        pullThreshold=Math.max(h.dp(16),ViewConfiguration.get(h).getScaledTouchSlop());
        networks=h.getSystemService(ConnectivityManager.class);
        paint.setTypeface(Typeface.create("sans-serif",Typeface.BOLD));
        paint.setTextAlign(Paint.Align.LEFT);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
        setVisibility(GONE);
    }
    void monitor(boolean start){
        if(start==running)return;
        running=start;
        if(!running){
            pulling=false;
            h.unregisterReceiver(changes);
            if(callback!=null){
                try{networks.unregisterNetworkCallback(callback);}catch(RuntimeException ignored){}
                callback=null;
            }
            return;
        }
        IntentFilter filter=new IntentFilter(Intent.ACTION_TIME_TICK);
        filter.addAction(Intent.ACTION_TIME_CHANGED);filter.addAction(Intent.ACTION_TIMEZONE_CHANGED);
        filter.addAction(Intent.ACTION_BATTERY_CHANGED);
        Intent initial=Build.VERSION.SDK_INT>=33?h.registerReceiver(changes,filter,Context.RECEIVER_NOT_EXPORTED):
                h.registerReceiver(changes,filter);
        if(initial!=null)readBattery(initial);
        if(networks!=null){
            callback=new ConnectivityManager.NetworkCallback(){
                @Override public void onAvailable(Network n){update();}
                @Override public void onLost(Network n){update();}
                @Override public void onCapabilitiesChanged(Network n,NetworkCapabilities c){update();}
            };
            try{networks.registerDefaultNetworkCallback(callback,new Handler(Looper.getMainLooper()));}
            catch(RuntimeException denied){callback=null;}
        }
        update();
    }
    private void readBattery(Intent state){
        int level=state.getIntExtra(BatteryManager.EXTRA_LEVEL,-1),scale=state.getIntExtra(BatteryManager.EXTRA_SCALE,0);
        battery=level<0||scale<1||!state.getBooleanExtra(BatteryManager.EXTRA_PRESENT,true)?-1:
                Layout.clamp(Math.round(100f*level/scale),0,100);
        int status=state.getIntExtra(BatteryManager.EXTRA_STATUS,-1);
        charging=status==BatteryManager.BATTERY_STATUS_CHARGING||
            status==BatteryManager.BATTERY_STATUS_FULL&&state.getIntExtra(BatteryManager.EXTRA_PLUGGED,0)!=0;
    }
    void update(){
        if(!running)return;
        time=DateFormat.format(DateFormat.is24HourFormat(h)?"H:mm":"h:mm",System.currentTimeMillis()).toString();
        wifi=cellular=false;signal=-1;
        try{
            NetworkCapabilities caps=networks==null?null:networks.getNetworkCapabilities(networks.getActiveNetwork());
            wifi=caps!=null&&caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI);
            cellular=caps!=null&&caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR);
        }catch(SecurityException ignored){}
        // Some ROMs withhold modem information. Omit it instead of asking for phone permissions.
        if(Build.VERSION.SDK_INT>=28){
            try{
                TelephonyManager phone=h.getSystemService(TelephonyManager.class);
                if(phone!=null&&phone.getSimState()==TelephonyManager.SIM_STATE_READY){
                    SignalStrength strength=phone.getSignalStrength();
                    if(strength!=null)signal=Layout.clamp(strength.getLevel(),0,4);
                }
            }catch(RuntimeException unavailable){}
        }
        setContentDescription(time+(signal<0?"":"，移动信号 "+signal+" 格")+
            (wifi?"，无线局域网":cellular?"，移动数据":"")+
            (battery>=0?"，电量 "+battery+"%"+(charging?"，充电中":""):""));
        invalidate();
    }
    void insets(WindowInsets in,int height){
        leftEdge=rightEdge=0;
        if(Build.VERSION.SDK_INT>=28&&in.getDisplayCutout()!=null){
            int width=getWidth()>0?getWidth():getResources().getDisplayMetrics().widthPixels;
            for(Rect gap:in.getDisplayCutout().getBoundingRects()){
                if(gap.top>=height||gap.bottom<=0)continue;
                // Leave the middle free for a notch. Move past a left/right camera hole.
                if(gap.right<width*.40f)leftEdge=Math.max(leftEdge,gap.right+h.dp(9));
                if(gap.left>width*.60f)rightEdge=Math.max(rightEdge,width-gap.left+h.dp(9));
            }
        }
        invalidate();
    }
    static boolean unifiedPanel(){
        // Smartisan OS 8 on the Pro 3 accepts expandSettingsPanel but does nothing.
        // Its notification panel contains both tabs, including the control page.
        return Build.VERSION.SDK_INT==29&&"SMARTISAN".equalsIgnoreCase(Build.BRAND)
            &&"DT1901A".equalsIgnoreCase(Build.MODEL);
    }
    static String pullHint(){
        return unifiedPanel()?"从顶部下滑一次，点面板底部切换通知和控制。":
            "左上角下滑查看通知，右上角下滑打开快捷设置。";
    }
    // Only gestures that begin on this strip can open a panel. The grid below it
    // keeps its own gestures for search, paging and drag-and-drop.
    @Override public boolean onTouchEvent(MotionEvent e){
        int action=e.getActionMasked();
        if(action==MotionEvent.ACTION_DOWN){
            pulling=running&&h.customStatus()&&getVisibility()==VISIBLE&&e.getPointerCount()==1;
            startX=e.getX();startY=e.getY();
            return pulling;
        }
        if(!pulling)return true;
        if(action==MotionEvent.ACTION_CANCEL||e.getPointerCount()!=1||!running||!h.customStatus()){
            pulling=false;return true;
        }
        if(action==MotionEvent.ACTION_MOVE||action==MotionEvent.ACTION_UP){
            float dy=e.getY()-startY,dx=Math.abs(e.getX()-startX);
            if(dy>=pullThreshold&&dy>dx*1.35f){
                pulling=false;
                h.expandSystemPanel(!unifiedPanel()&&startX>=getWidth()*2f/3f);
            }else if(action==MotionEvent.ACTION_UP||dy<=-pullThreshold||dx>=pullThreshold&&dx>dy){
                pulling=false;
            }
        }
        return true;
    }
    @Override protected void onDraw(Canvas c){
        float d=density,w=getWidth()/d;
        int save=c.save();c.translate(0,getHeight()*.50f);c.scale(d,d);
        float pad=Math.min(31,w*.072f),left=Math.max(pad,leftEdge/d),right=w-Math.max(pad,rightEdge/d);
        paint.setColor(Color.WHITE);paint.setStyle(Paint.Style.FILL);
        paint.setShadowLayer(1.5f,0,.45f,0x48000000);
        paint.setTextSize(17);paint.setLetterSpacing(.007f);
        c.drawText(time,left,-(paint.ascent()+paint.descent())*.5f,paint);
        if(battery>=0){
            float x=right-27;
            paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(1.2f);paint.setColor(0xbfffffff);
            c.drawRoundRect(x,-6,x+24,6,3.4f,3.4f,paint);
            paint.setStyle(Paint.Style.FILL);c.drawRoundRect(x+25.6f,-2.3f,x+27.3f,2.3f,1.1f,1.1f,paint);
            paint.setColor(charging?0xff53ec89:battery<=20?0xffff574a:Color.WHITE);
            if(battery>0)c.drawRoundRect(x+1.6f,-4.45f,x+1.6f+20.8f*battery/100f,4.45f,1.9f,1.9f,paint);
            if(charging){
                paint.setColor(battery>=65?0xff145437:Color.WHITE);
                bolt.reset();bolt.moveTo(x+13.8f,-5.9f);bolt.lineTo(x+8.7f,.6f);bolt.lineTo(x+12,.6f);
                bolt.lineTo(x+10.6f,5.8f);bolt.lineTo(x+15.8f,-.6f);bolt.lineTo(x+12.4f,-.6f);bolt.close();
                c.drawPath(bolt,paint);
            }
            right=x-6;
        }
        paint.setColor(Color.WHITE);
        if(wifi){
            // A connection glyph, not invented RSSI levels.
            float x=right-8.6f;
            for(int i=0;i<3;i++){
                float r=3.4f+i*4.6f;
                arc.set(x-r,6.8f-r,x+r,6.8f+r);
                if(i==0)c.drawArc(arc,224,92,true,paint);
                else{
                    paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(2.65f);
                    c.drawArc(arc,224,92,false,paint);
                }
            }
            paint.setStyle(Paint.Style.FILL);right-=24;
        }else if(cellular&&signal<0){
            paint.setTextSize(11);c.drawText("数据",right-22,4,paint);right-=27;
        }
        if(signal>=0&&right-19>left+58){
            for(int i=0;i<4;i++){
                paint.setColor(i<signal?Color.WHITE:0x55ffffff);
                float x=right-18+i*4.9f;
                c.drawRoundRect(x,1.3f-i*2.55f,x+3.55f,6,1,1,paint);
            }
        }
        paint.clearShadowLayer();c.restoreToCount(save);
    }
}
