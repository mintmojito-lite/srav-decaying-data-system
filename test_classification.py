from classifier import WeightedSumClassifier

def run_classification_test():
    print("--- Running Classification Accuracy Test ---")
    classifier = WeightedSumClassifier()

    # Ground truth dataset (add more examples!)
    test_data = [
        # (filename, content, source_email, expected_policy)
        ("salaries.xlsx", b"Employee John SSN 123-45-6789 salary $100k", "finance@company.com", "HIGH"),
        ("contract.pdf", b"This is a private legal document", "legal@company-legal.com", "HIGH"),
        ("passwords.zip", b"some binary data", "it@company.com", "HIGH"),
        ("menu.pdf", b"Lunch menu: Pizza, Salad, Soup", "newsletter@food.com", "LOW"),
        ("photo.jpg", b"\xff\xd8\xff\xe0", "user@gmail.com", "LOW"), # JPEG header
        ("team_photo.png", b"png data...", "user@gmail.com", "LOW"),
        ("memo.txt", b"Team meeting notes from yesterday's internal report", "manager@company.com", "MEDIUM"),
        ("Q4_Report.pdf", b"This internal report outlines our quarterly numbers.", "manager@company.com", "MEDIUM"),
        ("small_key.txt", b"a-key", "it@company.com", "MEDIUM"), # Small file = medium
        ("marketing_banner.jpg", b"jpeg data...", "marketing@company.com", "LOW"),
    ]

    results = {"correct": 0, "total": len(test_data)}
    # This matrix will show us *how* it failed
    confusion_matrix = {"HIGH": {}, "MEDIUM": {}, "LOW": {}}

    print(f"Testing on {len(test_data)} labeled examples...\n")

    for filename, content, source, expected in test_data:
        result = classifier.classify(filename, content, source)
        predicted = result["policy"].split("-")[0]  # Get HIGH/MEDIUM/LOW
        
        if predicted == expected:
            results["correct"] += 1
        else:
            # --- THIS IS THE NEW BLOCK ---
            print(f"  [!] MISSED: '{filename}'")
            print(f"      - Expected: {expected}")
            print(f"      - Predicted: {predicted} (Score: {result['score']})")
            print(f"      - Breakdown: {result['breakdown']}\n")
            # ---------------------------
        
        # Build confusion matrix
        if expected not in confusion_matrix:
            confusion_matrix[expected] = {}
        confusion_matrix[expected][predicted] = confusion_matrix[expected].get(predicted, 0) + 1

    accuracy = results["correct"] / results["total"] * 100
    print(f"--- Results ---")
    print(f"Accuracy: {accuracy:.1f}% ({results['correct']}/{results['total']})")
    
    print("\nConfusion Matrix (Expected vs. Predicted):")
    print(f"{'':<10} | {'PRED_HIGH':<10} | {'PRED_MED':<10} | {'PRED_LOW':<10}")
    print("-" * 46)
    for expected, preds in confusion_matrix.items():
        print(f"{expected:<10} | {preds.get('HIGH', 0):<10} | {preds.get('MEDIUM', 0):<10} | {preds.get('LOW', 0):<10}")

if __name__ == "__main__":
    run_classification_test()