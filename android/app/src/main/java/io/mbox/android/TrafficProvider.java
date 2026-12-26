package io.mbox.android;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.nio.file.Files;

/** A grant is valid only for its immutable, randomly named export. */
public final class TrafficProvider extends ContentProvider {
    private static File dir(Context c) { return new File(c.getCacheDir(), "traffic-share"); }
    private static Uri uri(Context c, File file) {
        return new Uri.Builder().scheme("content").authority(c.getPackageName()+".traffic")
                .appendPath(file.getName()).build();
    }
    static void clear(Context c) {
        File[] files=dir(c).listFiles();
        if (files!=null) for (File file : files) {
            c.revokeUriPermission(uri(c,file),Intent.FLAG_GRANT_READ_URI_PERMISSION);
            file.delete();
        }
    }
    static Uri create(Context c, byte[] json) throws IOException {
        clear(c);
        File root=dir(c);
        if (!root.isDirectory() && !root.mkdir()) throw new IOException();
        File file=File.createTempFile("mbox-traffic-stats-", ".json", root);
        Files.write(file.toPath(),json);
        return uri(c,file);
    }
    private File checked(Uri u) {
        String name=u.getLastPathSegment();
        if (name==null || !name.matches("mbox-traffic-stats-[0-9]+\\.json")) throw new SecurityException();
        File f=new File(dir(getContext()), name);
        if (!uri(getContext(),f).equals(u) || !f.isFile()
                || Math.abs(System.currentTimeMillis()-f.lastModified())>3600000L) throw new SecurityException();
        return f;
    }
    @Override public boolean onCreate() { return true; }
    @Override public String getType(Uri uri) { checked(uri); return "application/json"; }
    @Override public ParcelFileDescriptor openFile(Uri uri,String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) throw new SecurityException();
        return ParcelFileDescriptor.open(checked(uri), ParcelFileDescriptor.MODE_READ_ONLY);
    }
    @Override public Cursor query(Uri uri,String[] projection,String selection,String[] args,String order) {
        File file=checked(uri);
        String[] cols=projection==null ? new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE}:projection;
        MatrixCursor cursor=new MatrixCursor(cols);
        Object[] values=new Object[cols.length];
        for (int i=0;i<cols.length;i++) {
            if (OpenableColumns.DISPLAY_NAME.equals(cols[i])) values[i]=file.getName();
            if (OpenableColumns.SIZE.equals(cols[i])) values[i]=file.length();
        }
        cursor.addRow(values);
        return cursor;
    }
    @Override public Uri insert(Uri u,ContentValues v) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri u,ContentValues v,String s,String[] a) { throw new UnsupportedOperationException(); }
    @Override public int delete(Uri u,String s,String[] a) { throw new UnsupportedOperationException(); }
}
