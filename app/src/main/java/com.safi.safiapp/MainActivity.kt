package com.safi.safiapp

import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import android.widget.Toast
import android.view.View

class MainActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        try {
            setContentView(R.layout.activity_main)
            // Initialize app components
            Toast.makeText(this, "SAFI App Started", Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            e.printStackTrace()
            // Fallback: simple toast if layout fails
            Toast.makeText(this, "SAFI Starting", Toast.LENGTH_SHORT).show()
        }
    }
}