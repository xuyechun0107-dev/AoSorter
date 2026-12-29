package com.aosorter.home;

import android.content.*;
import android.database.Cursor;
import android.database.sqlite.*;
import java.util.*;

/** Private layout snapshots only. Names protect automatic backups from normal trimming. */
final class Archive extends SQLiteOpenHelper {
    static final class Entry {
        final long id,time;
        final String name;
        final boolean automatic;
        final int screens,items;
        Entry(Cursor c){
            id=c.getLong(0);time=c.getLong(1);name=c.getString(2);
            automatic=c.getInt(3)!=0;screens=c.getInt(4);items=c.getInt(5);
        }
    }
    private final SharedPreferences settings;
    Archive(Context context){
        super(context,"layouts.db",null,1);
        settings=context.getSharedPreferences("archive",Context.MODE_PRIVATE);
    }
    @Override public void onCreate(SQLiteDatabase db){
        db.execSQL("CREATE TABLE layouts (id INTEGER PRIMARY KEY AUTOINCREMENT, saved INTEGER NOT NULL,"+
            " name TEXT NOT NULL, auto INTEGER NOT NULL, screens INTEGER NOT NULL, items INTEGER NOT NULL, body TEXT NOT NULL)");
    }
    @Override public void onUpgrade(SQLiteDatabase db,int before,int after){
        throw new SQLiteException("不支持的布局备份版本");
    }
    int limit(){return settings.getInt("limit",10);}
    void setLimit(int amount){
        if(amount!=0&&amount!=5&&amount!=10&&amount!=20)throw new IllegalArgumentException();
        settings.edit().putInt("limit",amount).apply();
        trim(getWritableDatabase());
    }
    private void trim(SQLiteDatabase db){
        int n=limit();
        if(n>0)db.execSQL("DELETE FROM layouts WHERE id IN (SELECT id FROM layouts WHERE auto=1 AND name='' ORDER BY id DESC LIMIT -1 OFFSET "+n+")");
    }
    long save(Layout layout,String label,boolean automatic){
        if(layout.board==null)throw new IllegalArgumentException("尚未读取桌面");
        SQLiteDatabase db=getWritableDatabase();
        ContentValues row=new ContentValues();
        row.put("saved",System.currentTimeMillis());row.put("name",label.trim());row.put("auto",automatic?1:0);
        row.put("screens",layout.board.pages.size());row.put("items",layout.board.entries().size());
        row.put("body",layout.snapshot());
        db.beginTransaction();
        try{
            long id=db.insertOrThrow("layouts",null,row);
            if(automatic)trim(db);
            db.setTransactionSuccessful();return id;
        }finally{db.endTransaction();}
    }
    List<Entry> list(){
        List<Entry> list=new ArrayList<>();
        try(Cursor c=getReadableDatabase().rawQuery("SELECT id,saved,name,auto,screens,items FROM layouts ORDER BY id DESC",null)){
            while(c.moveToNext())list.add(new Entry(c));
        }
        return list;
    }
    String read(long id){
        try(Cursor c=getReadableDatabase().rawQuery("SELECT body FROM layouts WHERE id=?",new String[]{String.valueOf(id)})){
            if(!c.moveToFirst())throw new IllegalArgumentException("备份已移除");
            return c.getString(0);
        }
    }
    void rename(long id,String label){
        ContentValues row=new ContentValues();row.put("name",label.trim());
        getWritableDatabase().update("layouts",row,"id=?",new String[]{String.valueOf(id)});
    }
    void remove(Collection<Long> ids){
        SQLiteDatabase db=getWritableDatabase();db.beginTransaction();
        try{
            for(Long id:ids)db.delete("layouts","id=?",new String[]{String.valueOf(id)});
            db.setTransactionSuccessful();
        }finally{db.endTransaction();}
    }
}
