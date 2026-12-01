package io.mbox.android;

import android.content.Context;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** Encrypted local catalog of direct provisioning links; no plaintext link persisted. */
final class DirectProfiles {
    static final class Entry {
        final String id, name, flag;
        Entry(String id, String name, String flag) { this.id = id; this.name = name; this.flag = flag; }
    }
    private static final String FOLDER = "direct-profiles-v1";
    private static final int MAX_PROFILES = 32;

    private static File folder(Context c) { return new File(c.getFilesDir(), FOLDER); }
    private static File file(Context c, String id) { return new File(folder(c), id + ".enc"); }
    private static boolean validId(String id) { return id != null && id.matches("[0-9a-f]{64}"); }
    private static String fingerprint(ProfileStore.Candidate p) throws Exception {
        // The exit belongs to the identity of a local profile, not only the server.
        String identity = p.clientId + "|" + p.serverPublicKey + "|" + p.endpoint + "|" + p.quicUrl + "|" + p.egressId;
        byte[] data = MessageDigest.getInstance("SHA-256").digest(identity.getBytes(StandardCharsets.UTF_8));
        StringBuilder hex = new StringBuilder(64);
        for (byte b : data) hex.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        return hex.toString();
    }
    static synchronized void save(Context c, String raw) throws Exception {
        String id = store(c, raw);
        c.getSharedPreferences(FOLDER, Context.MODE_PRIVATE).edit().putString("active", id).commit();
    }

    /** Persist a direct profile without changing the active VPN or profile selection. */
    static synchronized String store(Context c, String raw) throws Exception {
        String link = ProfileStore.extractProvisioningLink(raw);
        ProfileStore.Candidate candidate = ProfileStore.parseLink(link);
        String id = fingerprint(candidate);
        File directory = folder(c);
        if (!directory.isDirectory() && !directory.mkdirs()) throw new Exception("Cannot create profile catalog");
        File[] present = directory.listFiles((d, name) -> name.matches("[0-9a-f]{64}\\.enc"));
        if (!file(c, id).isFile() && present != null && present.length >= MAX_PROFILES)
            throw new Exception("Direct profile catalog is full");
        File pending = new File(directory, id + ".next");
        try {
            CredentialVault.encryptToFile(pending, link);
            Files.move(pending.toPath(), file(c, id).toPath(),
                    StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } finally { pending.delete(); }
        return id;
    }
    static synchronized List<Entry> list(Context c) throws Exception {
        File[] files = folder(c).listFiles((dir, name) -> name.matches("[0-9a-f]{64}\\.enc"));
        List<Entry> result = new ArrayList<>();
        if (files == null || files.length == 0) {
            // One-time migration for the user's already-imported beta.4.4 direct link.
            if (SubscriptionStore.hasDirect(c)) save(c, SubscriptionStore.readDirectForMigration(c));
            files = folder(c).listFiles((dir, name) -> name.matches("[0-9a-f]{64}\\.enc"));
        }
        if (files == null) return result;
        for (File f : files) {
            if (!Files.isSymbolicLink(f.toPath())) {
                String id = f.getName().substring(0, 64);
                ProfileStore.Candidate candidate = ProfileStore.parseLink(CredentialVault.decryptFromFile(f));
                String canonical = fingerprint(candidate);
                if (!id.equals(canonical)) {
                    // One-time migration from the old fingerprint (without egress).
                    // A collision is not resolved by overwriting unknown credentials.
                    File target = file(c, canonical);
                    if (target.exists()) throw new Exception("Local profile identity collision");
                    Files.move(f.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE);
                    if (id.equals(c.getSharedPreferences(FOLDER, Context.MODE_PRIVATE)
                            .getString("active", ""))) {
                        if (!c.getSharedPreferences(FOLDER, Context.MODE_PRIVATE).edit()
                                .putString("active", canonical).commit())
                            throw new Exception("Could not migrate selected local profile");
                    }
                    id = canonical;
                }
                result.add(new Entry(id, candidate.name, ProfileFlag.forExit(candidate.egressId)));
            }
        }
        result.sort(Comparator.comparing(x -> x.name));
        return result;
    }
    static synchronized void activate(Context c, String id) throws Exception {
        if (!validId(id) || !file(c, id).isFile() || Files.isSymbolicLink(file(c, id).toPath()))
            throw new Exception("Unknown direct profile");
        String raw = CredentialVault.decryptFromFile(file(c, id));
        ProfileStore.Candidate candidate = ProfileStore.parseLink(raw);
        if (!id.equals(fingerprint(candidate))) throw new SecurityException("Profile identity mismatch");
        ProfileStore.commitCandidate(c, candidate);
        SubscriptionStore.saveDirect(c, raw);
        c.getSharedPreferences(FOLDER, Context.MODE_PRIVATE).edit().putString("active", id).commit();
    }
    static synchronized void deleteActive(Context c) throws Exception {
        String id = c.getSharedPreferences(FOLDER, Context.MODE_PRIVATE).getString("active", "");
        if (validId(id)) Files.deleteIfExists(file(c, id).toPath());
        c.getSharedPreferences(FOLDER, Context.MODE_PRIVATE).edit().remove("active").commit();
    }
    static String active(Context c) {
        if (!SubscriptionStore.activeId(c).isEmpty()) return "";
        String id = c.getSharedPreferences(FOLDER, Context.MODE_PRIVATE).getString("active", "");
        return validId(id) && file(c, id).isFile() &&
                !Files.isSymbolicLink(file(c, id).toPath()) ? id : "";
    }
    private DirectProfiles() {}
}
